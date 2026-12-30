<template>
  <custom-dialog
    v-model="dialogOpen"
    width="1000"
    height="auto"
    title="الملف الشامل لبيانات الطالب"
    :subTitle="student ? `${student.name_ar} (رقم القيد: ${student.academic_number || 'غير مسجل'})` : ''"
  >
    <div v-if="student" class="pa-4">
      <v-card class="pa-5 mb-5 rounded-2xl border-subtle profile-header-card" elevation="0">
        <div class="d-flex flex-column flex-sm-row align-center gap-4">
          <v-avatar size="84" :color="student.gender === 2 ? 'pink-lighten-4' : 'primary-lighten-4'" class="elevation-2 border overflow-hidden">
            <v-img v-if="student.student_image" :src="getImageUrl(student.student_image)" cover />
            <v-icon v-else size="44" :color="student.gender === 2 ? 'pink' : 'primary'">
              {{ student.gender === 2 ? 'mdi-account-heart-outline' : 'mdi-account-tie-outline' }}
            </v-icon>
          </v-avatar>

          <div class="flex-grow-1 text-center text-sm-start">
            <div class="d-flex flex-wrap align-center justify-center justify-sm-start gap-2 mb-1">
              <h2 class="text-h6 font-weight-bold text-on-surface mb-0">{{ student.name_ar }}</h2>
              <v-chip size="small" :color="student.is_active ? 'success' : 'error'" variant="tonal" class="font-weight-medium">
                <v-icon start size="14">{{ student.is_active ? 'mdi-check-circle' : 'mdi-close-circle' }}</v-icon>
                {{ student.is_active ? 'حساب مفعل' : 'حساب غير مفعل' }}
              </v-chip>
              <v-chip size="small" :color="student.gender === 2 ? 'secondary' : 'primary'" variant="tonal" class="font-weight-medium">
                <v-icon start size="14">{{ student.gender === 2 ? 'mdi-gender-female' : 'mdi-gender-male' }}</v-icon>
                {{ student.gender_display || (student.gender === 2 ? 'أنثى' : 'ذكر') }}
              </v-chip>
            </div>

            <div class="text-subtitle-2 text-medium-emphasis font-mono mb-2" v-if="student.name_en">{{ student.name_en }}</div>

            <div class="d-flex flex-wrap align-center justify-center justify-sm-start gap-2">
              <v-chip size="small" color="primary" variant="outlined" class="font-weight-medium font-mono">
                <v-icon start size="14">mdi-card-account-details-outline</v-icon>
                الرقم الأكاديمي: {{ student.academic_number || '-' }}
              </v-chip>
              <v-chip v-if="student.student_id" size="small" color="info" variant="outlined" class="font-weight-medium font-mono">
                <v-icon start size="14">mdi-identifier</v-icon>
                معرف الطالب / الرقم الوطني: {{ student.student_id }}
              </v-chip>
              <v-chip size="small" :color="institutionTypeColor" variant="outlined" class="font-weight-medium">
                <v-icon start size="14">{{ institutionTypeIcon }}</v-icon>
                {{ institutionTypeLabel }}
              </v-chip>
            </div>
          </div>
        </div>
      </v-card>

      <v-tabs v-model="activeTab" color="primary" density="comfortable" class="mb-4 border-b">
        <v-tab value="personal" class="font-weight-bold"><v-icon start size="18">mdi-account-details</v-icon>البيانات الشخصية والهوية</v-tab>
        <v-tab value="guardian" class="font-weight-bold"><v-icon start size="18">mdi-account-child-circle</v-icon>ولي الأمر والتواصل</v-tab>
        <v-tab value="academic" class="font-weight-bold"><v-icon start size="18">mdi-school-outline</v-icon>المسار الأكاديمي والتسجيل</v-tab>
        <v-tab value="system" class="font-weight-bold"><v-icon start size="18">mdi-sync-circle</v-icon>بيانات المزامنة والحساب</v-tab>
      </v-tabs>

      <v-window v-model="activeTab">
        <v-window-item value="personal">
          <v-row dense>
            <v-col v-for="card in personalCards" :key="card.label" cols="12" sm="6" md="4">
              <div class="info-card pa-3 rounded-xl border">
                <div class="text-caption text-medium-emphasis">{{ card.label }}</div>
                <div class="text-body-1 font-weight-bold mt-1" :class="card.cls">
                  {{ card.value }}
                  <span v-if="card.sub" class="text-caption text-medium-emphasis ms-1">({{ card.sub }})</span>
                </div>
              </div>
            </v-col>
          </v-row>
        </v-window-item>

        <v-window-item value="guardian">
          <v-row dense>
            <v-col cols="12" sm="6">
              <div class="info-card pa-3 rounded-xl border">
                <div class="text-caption text-medium-emphasis">اسم ولي الأمر</div>
                <div class="text-body-1 font-weight-bold text-primary mt-1">
                  {{ (student.guardian_details && student.guardian_details.name) || student.parent_name || 'غير مسجل' }}
                </div>
              </div>
            </v-col>
            <v-col cols="12" sm="6">
              <div class="info-card pa-3 rounded-xl border">
                <div class="text-caption text-medium-emphasis">صلة القرابة بولي الأمر</div>
                <div class="text-body-1 font-weight-bold mt-1">{{ student.parent_relation || '-' }}</div>
              </div>
            </v-col>
            <template v-if="student.guardian_details">
              <v-col cols="12" sm="6" md="4">
                <div class="info-card pa-3 rounded-xl border">
                  <div class="text-caption text-medium-emphasis">هوية ولي الأمر</div>
                  <div class="text-body-1 font-weight-bold font-mono mt-1">
                    {{ student.guardian_details.identity_number || '-' }}
                    <span v-if="student.guardian_details.identity_type_display" class="text-caption text-medium-emphasis ms-1">
                      ({{ student.guardian_details.identity_type_display }})
                    </span>
                  </div>
                </div>
              </v-col>
              <v-col cols="12" sm="6" md="4">
                <div class="info-card pa-3 rounded-xl border">
                  <div class="text-caption text-medium-emphasis">هاتف / وظيفة ولي الأمر</div>
                  <div class="text-body-1 font-weight-bold mt-1">
                    {{ student.guardian_details.phone_number || '-' }}
                    <span v-if="student.guardian_details.job" class="text-caption text-medium-emphasis ms-1">- {{ student.guardian_details.job }}</span>
                  </div>
                </div>
              </v-col>
              <v-col cols="12" sm="6" md="4">
                <div class="info-card pa-3 rounded-xl border">
                  <div class="text-caption text-medium-emphasis">عنوان ولي الأمر</div>
                  <div class="text-body-1 font-weight-bold mt-1">{{ student.guardian_details.address || '-' }}</div>
                </div>
              </v-col>
            </template>
            <v-col cols="12" sm="6">
              <div class="info-card pa-3 rounded-xl border">
                <div class="text-caption text-medium-emphasis">رقم هاتف الطالب / الجوال</div>
                <div class="text-body-1 font-weight-bold font-mono mt-1 d-flex align-center gap-2" dir="ltr">
                  <v-icon size="16" color="success">mdi-phone</v-icon>
                  <span>{{ student.phone_number || '-' }}</span>
                  <custom-btn v-if="student.phone_number" type="show" :isIcon="true" label="نسخ الرقم" icon="mdi-content-copy" variant="text" title="نسخ الرقم" :click="() => copyToClipboard(student.phone_number)" />
                </div>
              </div>
            </v-col>
            <v-col cols="12" sm="6">
              <div class="info-card pa-3 rounded-xl border">
                <div class="text-caption text-medium-emphasis">هاتف المنزل / الثابت</div>
                <div class="text-body-1 font-weight-bold font-mono mt-1 d-flex align-center gap-2" dir="ltr">
                  <v-icon size="16" color="primary">mdi-deskphone</v-icon>
                  <span>{{ student.home_number || '-' }}</span>
                  <custom-btn v-if="student.home_number" type="show" :isIcon="true" label="نسخ الرقم" icon="mdi-content-copy" variant="text" title="نسخ الرقم" :click="() => copyToClipboard(student.home_number)" />
                </div>
              </div>
            </v-col>
            <v-col cols="12" sm="6">
              <div class="info-card pa-3 rounded-xl border">
                <div class="text-caption text-medium-emphasis">المحافظة</div>
                <div class="text-body-1 font-weight-bold mt-1">{{ student.governorate_name || '-' }}</div>
              </div>
            </v-col>
            <v-col cols="12" sm="6">
              <div class="info-card pa-3 rounded-xl border">
                <div class="text-caption text-medium-emphasis">المديرية</div>
                <div class="text-body-1 font-weight-bold mt-1">{{ student.directorate_name || '-' }}</div>
              </div>
            </v-col>
          </v-row>
        </v-window-item>

        <v-window-item value="academic">
          <v-row dense>
            <v-col cols="12" sm="6" md="4">
              <div class="info-card pa-3 rounded-xl border">
                <div class="text-caption text-medium-emphasis">نوع المنظومة التعليمية</div>
                <div class="text-body-1 font-weight-bold mt-1">{{ institutionTypeLabel }}</div>
              </div>
            </v-col>
            <v-col cols="12" sm="6" md="8">
              <div class="info-card pa-3 rounded-xl border">
                <div class="text-caption text-medium-emphasis">اسم المدرسة / المؤسسة التعليمية</div>
                <div class="text-body-1 font-weight-bold text-primary mt-1">{{ student.organization_name || '-' }}</div>
              </div>
            </v-col>
            <v-col cols="12" sm="6">
              <div class="info-card pa-3 rounded-xl border">
                <div class="text-caption text-medium-emphasis">المركز الامتحاني</div>
                <div class="text-body-1 font-weight-bold text-primary mt-1">
                  {{ student.exam_center_name || '-' }}
                  <span v-if="student.exam_center_code" class="text-caption font-mono text-medium-emphasis ms-1">({{ student.exam_center_code }})</span>
                </div>
              </div>
            </v-col>
            <v-col cols="12" sm="6">
              <div class="info-card pa-3 rounded-xl border">
                <div class="text-caption text-medium-emphasis">رقم الجلوس واللجنة الحالية</div>
                <div class="text-body-1 font-weight-bold font-mono mt-1">
                  {{ student.current_seat_number || '-' }}
                  <span v-if="student.current_committee_name" class="text-caption text-medium-emphasis ms-2">({{ student.current_committee_name }})</span>
                </div>
              </div>
            </v-col>
            <v-col cols="12">
              <div class="info-card pa-3 rounded-xl border">
                <div class="text-caption text-medium-emphasis">القيد والتصنيف الأكاديمي التفصيلي</div>
                <div class="text-body-1 font-weight-bold mt-1">{{ student.academic_info || '-' }}</div>
                <div class="d-flex flex-wrap gap-2 mt-2" v-if="student.institution_type === 'university'">
                  <v-chip size="small" variant="tonal" color="info" class="font-weight-medium" v-if="student.university_college_name">الكلية: {{ student.university_college_name }}</v-chip>
                  <v-chip size="small" variant="tonal" color="info" class="font-weight-medium" v-if="student.university_department_name">القسم: {{ student.university_department_name }}</v-chip>
                  <v-chip size="small" variant="tonal" color="info" class="font-weight-medium" v-if="student.university_specialization_name">التخصص: {{ student.university_specialization_name }}</v-chip>
                  <v-chip size="small" variant="tonal" color="info" class="font-weight-medium" v-if="student.university_level_name">المستوى: {{ student.university_level_name }}</v-chip>
                </div>
                <div class="d-flex flex-wrap gap-2 mt-2" v-if="student.institution_type === 'institute'">
                  <v-chip size="small" variant="tonal" color="warning" class="font-weight-medium" v-if="student.institute_field_name">المجال: {{ student.institute_field_name }}</v-chip>
                  <v-chip size="small" variant="tonal" color="warning" class="font-weight-medium" v-if="student.institute_education_system_name">النظام: {{ student.institute_education_system_name }}</v-chip>
                  <v-chip size="small" variant="tonal" color="warning" class="font-weight-medium" v-if="student.institute_specialization_name">التخصص: {{ student.institute_specialization_name }}</v-chip>
                  <v-chip size="small" variant="tonal" color="warning" class="font-weight-medium" v-if="student.institute_level_name">المستوى: {{ student.institute_level_name }}</v-chip>
                </div>
              </div>
            </v-col>
            <v-col cols="12" sm="6">
              <div class="info-card pa-3 rounded-xl border">
                <div class="text-caption text-medium-emphasis">سنة / تاريخ التسجيل الأكاديمي</div>
                <div class="text-body-1 font-weight-bold mt-1">{{ student.registration_year_name || 'غير محدد' }}</div>
              </div>
            </v-col>
            <v-col cols="12" sm="6">
              <div class="info-card pa-3 rounded-xl border">
                <div class="text-caption text-medium-emphasis">استمارة / نموذج التسجيل</div>
                <div class="mt-1" v-if="student.registration_form">
                  <v-btn size="small" color="primary" variant="tonal" prepend-icon="mdi-file-document-outline" :href="getImageUrl(student.registration_form)" target="_blank">عرض وتنزيل الاستمارة</v-btn>
                </div>
                <div v-else class="text-body-2 text-medium-emphasis mt-1">لم يتم إرفاق نموذج تسجيل</div>
              </div>
            </v-col>
          </v-row>
        </v-window-item>

        <v-window-item value="system">
          <v-row dense>
            <v-col cols="12" sm="6">
              <div class="info-card pa-3 rounded-xl border">
                <div class="text-caption text-medium-emphasis d-flex align-center justify-space-between">
                  <span>كلمة المرور الأولية (المهيأة عبر المزامنة)</span>
                  <v-chip size="x-small" color="warning" variant="tonal" class="font-weight-medium">سرية</v-chip>
                </div>
                <div class="d-flex align-center gap-2 mt-1">
                  <span class="font-mono font-weight-bold text-body-1">{{ showPlainPassword ? (student.plain_password || 'غير محددة') : '••••••••' }}</span>
                  <custom-btn type="show" :isIcon="true" :label="showPlainPassword ? 'إخفاء' : 'إظهار'" :icon="showPlainPassword ? 'mdi-eye-off' : 'mdi-eye'" variant="text" :click="() => { showPlainPassword = !showPlainPassword }" />
                  <custom-btn v-if="student.plain_password" type="show" :isIcon="true" label="نسخ كلمة المرور" icon="mdi-content-copy" variant="text" :click="() => copyToClipboard(student.plain_password)" />
                </div>
              </div>
            </v-col>
            <v-col cols="12" sm="6">
              <div class="info-card pa-3 rounded-xl border">
                <div class="text-caption text-medium-emphasis">نظام المصدر / جهة المزامنة</div>
                <div class="text-body-1 font-weight-bold mt-1">{{ student.source_system || 'نظام الكنترول المركزي' }}</div>
              </div>
            </v-col>
            <v-col cols="12" sm="6" md="4">
              <div class="info-card pa-3 rounded-xl border">
                <div class="text-caption text-medium-emphasis">معرف السجل بنظام المصدر (Portal ID)</div>
                <div class="text-body-1 font-weight-bold font-mono mt-1">{{ student.portal_id || 'غير متوفر' }}</div>
              </div>
            </v-col>
            <v-col cols="12" sm="6" md="4">
              <div class="info-card pa-3 rounded-xl border">
                <div class="text-caption text-medium-emphasis">تاريخ آخر مزامنة</div>
                <div class="text-body-1 font-weight-bold font-mono mt-1">{{ student.last_synced_at ? formatDate(student.last_synced_at) : 'لم تتم مزامنة سابقة' }}</div>
              </div>
            </v-col>
            <v-col cols="12" sm="6" md="4">
              <div class="info-card pa-3 rounded-xl border">
                <div class="text-caption text-medium-emphasis">تاريخ إنشاء السجل</div>
                <div class="text-body-1 font-weight-bold font-mono mt-1">{{ student.created_at ? formatDate(student.created_at) : '-' }}</div>
              </div>
            </v-col>
          </v-row>
        </v-window-item>
      </v-window>

      <div class="d-flex align-center justify-end gap-2 mt-6 pt-4 border-t">
        <custom-btn type="show" label="تعديل بيانات الطالب" icon="mdi-pencil-outline" color="primary" variant="tonal" class="font-weight-bold px-4" :click="onEditClick" />
        <custom-btn type="cancel" label="إغلاق" :click="() => { dialogOpen = false }" />
      </div>
    </div>
  </custom-dialog>
</template>

<script>
export default {
  name: 'StudentDetailsDialog',
  props: {
    modelValue: { type: Boolean, default: false },
    student: { type: Object, default: null },
    getImageUrl: { type: Function, required: true },
    formatDate: { type: Function, required: true },
  },
  emits: ['update:modelValue', 'edit'],
  data() {
    return {
      activeTab: 'personal',
      showPlainPassword: false,
    };
  },
  computed: {
    dialogOpen: {
      get() { return this.modelValue; },
      set(v) { this.$emit('update:modelValue', v); },
    },
    institutionTypeLabel() {
      const t = this.student?.institution_type;
      if (t === 'university') return 'تعليم جامعي';
      if (t === 'institute') return 'معاهد وتدريب مهني';
      return 'تعليم مدرسي';
    },
    institutionTypeColor() {
      const t = this.student?.institution_type;
      if (t === 'university') return 'info';
      if (t === 'institute') return 'warning';
      return 'primary';
    },
    institutionTypeIcon() {
      const t = this.student?.institution_type;
      if (t === 'university') return 'mdi-town-hall';
      if (t === 'institute') return 'mdi-certificate-outline';
      return 'mdi-school-outline';
    },
    calculatedAge() {
      if (!this.student?.birthdate) return null;
      try {
        const birth = new Date(this.student.birthdate);
        const now = new Date();
        let years = now.getFullYear() - birth.getFullYear();
        const m = now.getMonth() - birth.getMonth();
        if (m < 0 || (m === 0 && now.getDate() < birth.getDate())) years--;
        return years > 0 ? `${years} سنة` : null;
      } catch {
        return null;
      }
    },
    personalCards() {
      const s = this.student || {};
      return [
        { label: 'معرف الطالب / الرقم الوطني (Student ID)', value: s.student_id || 'غير مسجل', cls: 'font-mono text-primary' },
        { label: 'الرقم الأكاديمي / رقم القيد', value: s.academic_number || '-', cls: 'font-mono text-primary' },
        { label: 'الجنسية', value: s.nationality_name || '-' },
        { label: 'الدولة ومحل الإقامة', value: s.country_name || '-' },
        { label: 'تاريخ الميلاد', value: s.birthdate || '-', sub: this.calculatedAge, cls: 'font-mono' },
        { label: 'مكان الميلاد', value: s.birth_place || '-' },
        { label: 'الديانة', value: s.religion_name || s.religion || 'غير محدد' },
        { label: 'الجنس', value: s.gender_display || (s.gender === 2 ? 'أنثى' : 'ذكر') },
        { label: 'العنوان السكني التفصيلي', value: s.address || '-' },
      ];
    },
  },
  watch: {
    modelValue(open) {
      if (open) {
        this.activeTab = 'personal';
        this.showPlainPassword = false;
      }
    },
  },
  methods: {
    onEditClick() {
      if (this.student) {
        const copy = { ...this.student };
        this.dialogOpen = false;
        this.$emit('edit', copy);
      }
    },
    copyToClipboard(text) {
      if (text && navigator.clipboard?.writeText) {
        navigator.clipboard.writeText(String(text));
        if (this.$toast?.success) this.$toast.success('تم النسخ إلى الحافظة');
      }
    },
  },
};
</script>

<style scoped>
.profile-header-card {
  background: linear-gradient(135deg, rgba(var(--v-theme-primary), 0.04) 0%, rgba(var(--v-theme-surface), 1) 100%) !important;
  border: 1px solid rgba(var(--v-theme-primary), 0.15) !important;
}
.info-card {
  background: rgba(var(--v-theme-surface), 0.7);
  border-color: rgba(var(--v-border-color), 0.15) !important;
  transition: all 0.2s ease-in-out;
  min-height: 72px;
}
.info-card:hover {
  background: rgba(var(--v-theme-surface), 1);
  border-color: rgba(var(--v-theme-primary), 0.3) !important;
  box-shadow: 0 2px 8px rgba(0, 0, 0, 0.04);
}
.gap-2 { gap: 8px; }
.gap-4 { gap: 16px; }
</style>
