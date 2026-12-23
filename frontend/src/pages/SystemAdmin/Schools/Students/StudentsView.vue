<template>
  <div class="students-master-view">
    <!-- Add Student Dialog & Quick Edit Student Dialog -->
    <add-students v-model="drawer" :data="data" :getData="getData" />
    <quick-edit-student-dialog v-model="editDialog" :student="editStudentData" :getData="getData" />

    <!-- ── Official Sector Tabs Bar ── -->
    <div class="sector-tabs-card mb-4" role="tablist" aria-label="القطاع التعليمي">
      <button
        type="button"
        role="tab"
        class="sector-tab-item"
        :aria-selected="filterInstitutionType === 'school'"
        :class="{ 'is-active': filterInstitutionType === 'school' }"
        @click="onInstitutionTypeChange('school')"
      >
        <span class="sector-tab-icon"><v-icon size="20">mdi-school-outline</v-icon></span>
        <span class="sector-tab-text">
          <span class="sector-tab-title">مدارس التعليم العام</span>
          <span class="sector-tab-sub">التعليم الأساسي والثانوي</span>
        </span>
      </button>

      <button
        type="button"
        role="tab"
        class="sector-tab-item"
        :aria-selected="filterInstitutionType === 'university'"
        :class="{ 'is-active': filterInstitutionType === 'university' }"
        @click="onInstitutionTypeChange('university')"
      >
        <span class="sector-tab-icon"><v-icon size="20">mdi-town-hall</v-icon></span>
        <span class="sector-tab-text">
          <span class="sector-tab-title">الجامعات والكليات</span>
          <span class="sector-tab-sub">التعليم العالي والأكاديمي</span>
        </span>
      </button>

      <button
        type="button"
        role="tab"
        class="sector-tab-item"
        :aria-selected="filterInstitutionType === 'institute'"
        :class="{ 'is-active': filterInstitutionType === 'institute' }"
        @click="onInstitutionTypeChange('institute')"
      >
        <span class="sector-tab-icon"><v-icon size="20">mdi-certificate-outline</v-icon></span>
        <span class="sector-tab-text">
          <span class="sector-tab-title">المعاهد ومراكز التدريب</span>
          <span class="sector-tab-sub">التعليم المهني والتقني</span>
        </span>
      </button>
    </div>

    <!-- ── Comprehensive Filters Bar ── -->
    <filter-fields label="خيارات التصفية الأكاديمية والهرمية لسجلات الطلاب" class="main-card border-0 pa-5 rounded-2xl mb-6 elevation-1">
      <v-row dense class="align-start">
        <!-- 2. المحافظة والمديرية والمؤسسة التعليمية -->
        <v-col cols="12" sm="6" md="3">
          <auto-list
            v-model="filterGovernorate"
            name="Governorate"
            placeholder="المحافظة"
            label="المحافظة"
            cols="12"
            :add="false"
            @update:model-value="onGovernorateChange"
          />
        </v-col>

        <!-- المديرية: تظهر فقط للمدارس -->
        <v-col v-if="isSchoolFilter" cols="12" sm="6" md="3">
          <auto-list
            v-model="filterDirectorate"
            name="Directorate"
            :param="filterGovernorate"
            :placeholder="filterGovernorate ? 'اختر المديرية التابعة' : 'اختر المحافظة أولاً'"
            label="المديرية"
            cols="12"
            :add="false"
            :disabled="!filterGovernorate"
            @update:model-value="onDirectorateChange"
          />
        </v-col>

        <v-col cols="12" sm="6" md="3">
          <auto-list
            v-model="filterOrganization"
            name="Organization"
            :param="orgParam"
            :placeholder="orgPlaceholder"
            :label="orgFieldLabel"
            cols="12"
            :add="false"
            :disabled="isOrgDisabled"
          />
        </v-col>

        <!-- ── 4. التصنيف الأكاديمي التخصصي المشروط ── -->
        <!-- أ. فلاتر المدارس -->
        <template v-if="filterInstitutionType === 'school'">
          <v-col cols="12" sm="6" md="3">
            <auto-list
              v-model="filterStage"
              name="Stage"
              placeholder="المرحلة الدراسية"
              label="المرحلة الدراسية"
              cols="12"
              :add="false"
              @update:model-value="onStageChange"
            />
          </v-col>

          <v-col cols="12" sm="6" md="3">
            <auto-list
              v-model="filterClassTrack"
              name="ClassTrackByStage"
              :param="filterStage"
              :placeholder="filterStage ? 'الصف والمسار' : 'اختر المرحلة أولاً'"
              label="الصف والمسار الدراسي"
              cols="12"
              :add="false"
              :disabled="!filterStage"
            />
          </v-col>

          <v-col cols="12" sm="6" md="3">
            <auto-list
              v-model="filterExamCenter"
              name="ExamCenter"
              :param="{ governorate: filterGovernorate || undefined, directorate: filterDirectorate || undefined }"
              placeholder="المركز الامتحاني"
              label="المركز الامتحاني"
              cols="12"
              :add="false"
            />
          </v-col>
        </template>

        <!-- ب. فلاتر الجامعات -->
        <template v-if="filterInstitutionType === 'university'">
          <v-col cols="12" sm="6" md="3">
            <auto-list
              v-model="filterCollege"
              name="College"
              placeholder="الكلية الجامعية"
              label="الكلية الجامعية"
              cols="12"
              :add="false"
              @update:model-value="onCollegeChange"
            />
          </v-col>

          <v-col cols="12" sm="6" md="3">
            <auto-list
              v-model="filterDepartment"
              name="DepartmentByCollege"
              :param="filterCollege"
              :placeholder="filterCollege ? 'القسم الأكاديمي' : 'اختر الكلية أولاً'"
              label="القسم الأكاديمي"
              cols="12"
              :add="false"
              :disabled="!filterCollege"
              @update:model-value="onDepartmentChange"
            />
          </v-col>

          <v-col cols="12" sm="6" md="3">
            <auto-list
              v-model="filterSpecialization"
              name="Specialization"
              :param="filterDepartment || filterCollege"
              :placeholder="filterCollege ? 'التخصص والبرنامج' : 'اختر الكلية أو القسم أولاً'"
              label="التخصص والبرنامج"
              cols="12"
              :add="false"
              :disabled="!filterCollege && !filterDepartment"
            />
          </v-col>

          <v-col cols="12" sm="6" md="3">
            <auto-list
              v-model="filterEducationalLevel"
              name="EducationalLevels"
              placeholder="المستوى والدرجة الجامعية"
              label="المستوى والدرجة الجامعية"
              cols="12"
              :add="false"
            />
          </v-col>
        </template>

        <!-- ج. فلاتر المعاهد -->
        <template v-if="filterInstitutionType === 'institute'">
          <v-col cols="12" sm="6" md="3">
            <auto-list
              v-model="filterInstituteField"
              name="InstituteField"
              placeholder="المجال المهني / التقني"
              label="المجال المهني / التقني"
              cols="12"
              :add="false"
              @update:model-value="onInstituteFieldChange"
            />
          </v-col>

          <v-col cols="12" sm="6" md="3">
            <auto-list
              v-model="filterInstituteEducationSystem"
              name="InstituteEducationSystem"
              :param="filterInstituteField"
              placeholder="نظام التعليم والتدريب"
              label="نظام التعليم والتدريب"
              cols="12"
              :add="false"
              :disabled="!filterInstituteField"
            />
          </v-col>

          <v-col cols="12" sm="6" md="3">
            <auto-list
              v-model="filterInstituteSpecialization"
              name="InstituteSpecialization"
              :param="filterInstituteEducationSystem || filterInstituteField"
              :placeholder="filterInstituteField ? 'التخصص المهني' : 'اختر المجال أولاً'"
              label="التخصص المهني"
              cols="12"
              :add="false"
              :disabled="!filterInstituteField"
            />
          </v-col>

          <v-col cols="12" sm="6" md="3">
            <auto-list
              v-model="filterInstituteLevel"
              name="InstituteLevel"
              placeholder="المستوى التدريبي"
              label="المستوى التدريبي"
              cols="12"
              :add="false"
            />
          </v-col>
        </template>

        <!-- 5. الجنس وحالة التفعيل وأزرار التحكم -->
        <auto-list
          v-model="filterGender"
          name="LocalTextOption"
          :objects="genderOptions"
          cols="3"
          label="الجنس"
          icon="gender-male-female"
          :add="false"
        />

        <auto-list
          v-model="filterActive"
          name="LocalTextOption"
          :objects="activeOptions"
          cols="3"
          label="حالة التفعيل"
          icon="check-circle-outline"
          :add="false"
        />

        <auto-list
          v-model="filterReligion"
          name="Religion"
          cols="3"
          label="الديانة"
          :add="false"
        />

        <auto-list
          v-model="filterClassification"
          name="StudentClassification"
          cols="3"
          label="التصنيف"
          :add="false"
        />

        <!-- أزرار الإجراءات -->
        <v-col cols="auto" class="d-flex align-start align-self-start gap-2 py-2">
          <custom-btn
            type="filter"
            label="فلترة"
            color="primary"

            class="px-5"
            style="height: 40px;"
            :click="applyFilters"
          />
          <custom-btn
            icon="filter-off"
            :click="resetFilters"
            variant="tonal"
            color="error"
            label="الغاء فلترة"

            style="height: 40px;"
          />
        </v-col>
      </v-row>
    </filter-fields>

    <!-- ── Data Table (الجدول الرئيسي - الحقول الأساسية والمهمة) ── -->
    <custom-data-table
      ref="table"
      v-bind="{
        items,
        getData,
        headers,
        delItem: url,
        editItem,
        create: createStudent,
      }"
      :hasFilter="false"
      :log="false"
      :restore="false"
      :actionList="(item) => ([ { label: 'عرض الملف الشامل والتفاصيل المخفية', icon: 'eye-outline', color: 'info', onClick: () => openStudentDetailsModal(item) } ]).map((a) => ({ title_ar: a.label, title_en: a.label, click: a.onClick }))"
    >
      <template v-slot:item-slot="{ item, key }">
        <!-- 0. صورة الطالب -->
        <template v-if="key === 'student_image'">
          <div class="d-flex justify-center py-1">
            <v-avatar
              size="38"
              class="cursor-pointer border"
              :color="item.student_image ? undefined : (item.gender === 2 ? 'pink-lighten-5' : 'grey-lighten-3')"
              title="انقر لعرض الملف الشامل للطالب"
              @click="openStudentDetailsModal(item)"
            >
              <v-img
                v-if="item.student_image"
                :src="getImageUrl(item.student_image)"
                cover
                :alt="item.name_ar || 'صورة الطالب'"
              />
              <v-icon v-else size="20" :color="item.gender === 2 ? 'pink' : 'grey-darken-1'">
                mdi-account-outline
              </v-icon>
            </v-avatar>
          </div>
        </template>

        <!-- 1. معرف الطالب / الرقم الوطني -->
        <template v-else-if="key === 'student_id'">
          <span class="font-mono text-body-2" v-if="item.student_id">{{ item.student_id }}</span>
          <span v-else class="text-medium-emphasis">-</span>
        </template>

        <!-- 2. الرقم الأكاديمي -->
        <template v-else-if="key === 'academic_number'">
          <span class="font-mono text-body-2" v-if="item.academic_number">{{ item.academic_number }}</span>
          <span v-else class="text-medium-emphasis">-</span>
        </template>

        <!-- 2.1 معرف الكنترول -->
        <template v-else-if="key === 'control_id'">
          <span class="font-mono text-body-2" v-if="item.control_id">{{ item.control_id }}</span>
          <span v-else class="text-medium-emphasis">-</span>
        </template>

        <!-- 3. اسم الطالب مع إمكانية النقر للعرض -->
        <template v-else-if="key === 'name_ar'">
          <div class="py-1 cursor-pointer text-truncate" style="max-width: 220px;" @click="openStudentDetailsModal(item)" title="انقر لعرض الملف الشامل للطالب">
            <div class="text-body-2 text-high-emphasis text-truncate">
              {{ item.name_ar }}
            </div>
          </div>
        </template>

        <!-- 3.1 الاسم بالإنجليزية -->
        <template v-else-if="key === 'name_en'">
          <span class="text-body-2 font-mono" v-if="item.name_en">{{ item.name_en }}</span>
          <span v-else class="text-medium-emphasis">-</span>
        </template>

        <!-- 3.2 تصنيفات الطالب -->
        <template v-else-if="key === 'classification_details'">
          <div class="d-flex flex-wrap gap-1" v-if="item.classification_details && item.classification_details.length">
            <v-chip
              v-for="cls in item.classification_details"
              :key="cls.id"
              size="x-small"
              :color="cls.color || 'secondary'"
              variant="tonal"
            >
              {{ cls.name }}
            </v-chip>
          </div>
          <span v-else class="text-medium-emphasis">-</span>
        </template>

        <!-- 4. الجنس -->
        <template v-else-if="key === 'gender_display'">
          <span class="text-body-2">
            {{ item.gender_display || (item.gender === 1 ? 'ذكر' : 'أنثى') }}
          </span>
        </template>

        <!-- 5. الجنسية / الدولة / الديانة / مكان الميلاد / العنوان -->
        <template v-else-if="key === 'nationality_name'">
          <span class="text-body-2" v-if="item.nationality_name">{{ item.nationality_name }}</span>
          <span v-else class="text-medium-emphasis">-</span>
        </template>

        <template v-else-if="key === 'country_name'">
          <span class="text-body-2" v-if="item.country_name">{{ item.country_name }}</span>
          <span v-else class="text-medium-emphasis">-</span>
        </template>

        <template v-else-if="key === 'religion_name'">
          <span class="text-body-2" v-if="item.religion_name">{{ item.religion_name }}</span>
          <span v-else class="text-medium-emphasis">-</span>
        </template>

        <!-- 6. تاريخ ومكان الميلاد -->
        <template v-else-if="key === 'birthdate'">
          <span class="text-body-2 font-mono" v-if="item.birthdate">{{ item.birthdate }}</span>
          <span v-else class="text-medium-emphasis">-</span>
        </template>

        <template v-else-if="key === 'birth_place'">
          <span class="text-body-2" v-if="item.birth_place">{{ item.birth_place }}</span>
          <span v-else class="text-medium-emphasis">-</span>
        </template>

        <template v-else-if="key === 'address'">
          <span class="text-body-2 text-truncate d-inline-block" style="max-width: 200px;" v-if="item.address">{{ item.address }}</span>
          <span v-else class="text-medium-emphasis">-</span>
        </template>

        <!-- 7. ولي الأمر وصلة القرابة وهاتف ولي الأمر -->
        <template v-else-if="key === 'parent_name'">
          <span class="text-body-2 text-truncate d-inline-block" style="max-width: 190px;" v-if="item.parent_name || item.guardian_details?.name">
            {{ item.parent_name || item.guardian_details?.name }}
          </span>
          <span v-else class="text-medium-emphasis">-</span>
        </template>

        <template v-else-if="key === 'parent_relation'">
          <span class="text-body-2" v-if="item.parent_relation">{{ item.parent_relation }}</span>
          <span v-else class="text-medium-emphasis">-</span>
        </template>

        <template v-else-if="key === 'guardian_phone'">
          <span class="text-body-2 font-mono" dir="ltr" v-if="item.guardian_details?.phone_number">
            {{ item.guardian_details.phone_number }}
          </span>
          <span v-else class="text-medium-emphasis">-</span>
        </template>

        <!-- 8. حقول الانتساب الأكاديمي (مدارس / جامعات / معاهد) -->
        <template v-else-if="key === 'class_track_name'">
          <div v-if="item.class_track_name || item.stage_name">
            <div class="text-body-2">{{ item.class_track_name || '-' }}</div>
            <div class="text-caption text-medium-emphasis" v-if="item.stage_name">{{ item.stage_name }}</div>
          </div>
          <span v-else class="text-medium-emphasis">-</span>
        </template>

        <template v-else-if="key === 'stage_name'">
          <span class="text-body-2" v-if="item.stage_name">{{ item.stage_name }}</span>
          <span v-else class="text-medium-emphasis">-</span>
        </template>

        <template v-else-if="key === 'organization_name'">
          <span class="text-body-2 text-truncate d-inline-block" style="max-width: 210px;" v-if="item.organization_name">
            {{ item.organization_name }}
          </span>
          <span v-else class="text-medium-emphasis">-</span>
        </template>

        <template v-else-if="key === 'university_college_name'">
          <span class="text-body-2" v-if="item.university_college_name">{{ item.university_college_name }}</span>
          <span v-else class="text-medium-emphasis">-</span>
        </template>

        <template v-else-if="key === 'university_department_name'">
          <span class="text-body-2" v-if="item.university_department_name">{{ item.university_department_name }}</span>
          <span v-else class="text-medium-emphasis">-</span>
        </template>

        <template v-else-if="key === 'university_specialization_name'">
          <span class="text-body-2" v-if="item.university_specialization_name">{{ item.university_specialization_name }}</span>
          <span v-else class="text-medium-emphasis">-</span>
        </template>

        <template v-else-if="key === 'university_level_name'">
          <span class="text-body-2" v-if="item.university_level_name">{{ item.university_level_name }}</span>
          <span v-else class="text-medium-emphasis">-</span>
        </template>

        <template v-else-if="key === 'institute_field_name'">
          <span class="text-body-2" v-if="item.institute_field_name">{{ item.institute_field_name }}</span>
          <span v-else class="text-medium-emphasis">-</span>
        </template>

        <template v-else-if="key === 'institute_education_system_name'">
          <span class="text-body-2" v-if="item.institute_education_system_name">{{ item.institute_education_system_name }}</span>
          <span v-else class="text-medium-emphasis">-</span>
        </template>

        <template v-else-if="key === 'institute_specialization_name'">
          <span class="text-body-2" v-if="item.institute_specialization_name">{{ item.institute_specialization_name }}</span>
          <span v-else class="text-medium-emphasis">-</span>
        </template>

        <template v-else-if="key === 'institute_level_name'">
          <span class="text-body-2" v-if="item.institute_level_name">{{ item.institute_level_name }}</span>
          <span v-else class="text-medium-emphasis">-</span>
        </template>

        <!-- 11. سنة التسجيل -->
        <template v-else-if="key === 'registration_year_name'">
          <span class="font-mono text-body-2" v-if="item.registration_year_name">{{ item.registration_year_name }}</span>
          <span v-else class="text-medium-emphasis">-</span>
        </template>

        <!-- 12. المحافظة والمديرية -->
        <template v-else-if="key === 'governorate_name'">
          <span class="text-body-2" v-if="item.governorate_name">{{ item.governorate_name }}</span>
          <span v-else class="text-medium-emphasis">-</span>
        </template>

        <template v-else-if="key === 'directorate_name'">
          <span class="text-body-2" v-if="item.directorate_name">{{ item.directorate_name }}</span>
          <span v-else class="text-medium-emphasis">-</span>
        </template>

        <!-- 12.1 المركز الامتحاني -->
        <template v-else-if="key === 'exam_center_name'">
          <div v-if="item.exam_center_name">
            <div class="text-body-2 text-high-emphasis">{{ item.exam_center_name }}</div>
            <div class="text-caption text-medium-emphasis font-mono" v-if="item.exam_center_code">
              رمز: {{ item.exam_center_code }}
            </div>
          </div>
          <span v-else class="text-medium-emphasis">-</span>
        </template>

        <!-- 12.2 رقم الجلوس واللجنة -->
        <template v-else-if="key === 'current_seat_number'">
          <span class="font-mono text-body-2" v-if="item.current_seat_number">{{ item.current_seat_number }}</span>
          <span v-else class="text-medium-emphasis">-</span>
        </template>

        <template v-else-if="key === 'current_committee_name'">
          <span class="text-body-2" v-if="item.current_committee_name">{{ item.current_committee_name }}</span>
          <span v-else class="text-medium-emphasis">-</span>
        </template>

        <!-- 13. الهاتف وهاتف المنزل -->
        <template v-else-if="key === 'phone_number'">
          <span class="text-body-2 font-mono" dir="ltr" v-if="item.phone_number">{{ item.phone_number }}</span>
          <span v-else class="text-medium-emphasis">-</span>
        </template>

        <template v-else-if="key === 'home_number'">
          <span class="text-body-2 font-mono" dir="ltr" v-if="item.home_number">{{ item.home_number }}</span>
          <span v-else class="text-medium-emphasis">-</span>
        </template>

        <!-- 13.1 حقول المزامنة والنظام -->
        <template v-else-if="key === 'source_system'">
          <span class="text-body-2" v-if="item.source_system">{{ item.source_system }}</span>
          <span v-else class="text-medium-emphasis">-</span>
        </template>

        <template v-else-if="key === 'portal_id'">
          <span class="text-body-2 font-mono" v-if="item.portal_id">{{ item.portal_id }}</span>
          <span v-else class="text-medium-emphasis">-</span>
        </template>

        <template v-else-if="key === 'created_at'">
          <span class="text-body-2 font-mono" v-if="item.created_at">{{ formatDate(item.created_at) }}</span>
          <span v-else class="text-medium-emphasis">-</span>
        </template>

        <!-- 14. الحالة -->
        <template v-else-if="key === 'is_active'">
          <v-chip
            size="small"
            :color="item.is_active ? 'success' : 'error'"
            variant="tonal"
          >
            {{ item.is_active ? 'مفعل' : 'معطل' }}
          </v-chip>
        </template>

        <!-- 15. العمليات والإجراءات (زر العين لإظهار الحقول المخفية + التعديل + الحذف) -->
        
      </template>
    </custom-data-table>

    <!-- ══════════════════════════════════════════════════════════════ -->
    <!-- ── ديالوج الملف الشامل للطالب (زر العين - الحقول المخفية) ── -->
    <!-- ══════════════════════════════════════════════════════════════ -->
    <custom-dialog
      v-model="detailsDialog"
      width="1000"
      height="auto"
      title="الملف الشامل لبيانات الطالب"
      :subTitle="selectedStudent ? `${selectedStudent.name_ar} (رقم القيد: ${selectedStudent.academic_number || 'غير مسجل'})` : ''"
    >
      <div v-if="selectedStudent" class="pa-4">
        <!-- Profile Header Card (Zero-Gray Design) -->
        <v-card class="pa-5 mb-5 rounded-2xl border-subtle profile-header-card" elevation="0">
          <div class="d-flex flex-column flex-sm-row align-center gap-4">
            <v-avatar size="84" :color="selectedStudent.gender === 2 ? 'pink-lighten-4' : 'primary-lighten-4'" class="elevation-2 border overflow-hidden">
              <v-img
                v-if="selectedStudent.student_image"
                :src="getImageUrl(selectedStudent.student_image)"
                cover
              />
              <v-icon v-else size="44" :color="selectedStudent.gender === 2 ? 'pink' : 'primary'">
                {{ selectedStudent.gender === 2 ? 'mdi-account-heart-outline' : 'mdi-account-tie-outline' }}
              </v-icon>
            </v-avatar>

            <div class="flex-grow-1 text-center text-sm-start">
              <div class="d-flex flex-wrap align-center justify-center justify-sm-start gap-2 mb-1">
                <h2 class="text-h6 font-weight-black text-on-surface mb-0">{{ selectedStudent.name_ar }}</h2>
                <v-chip size="small" :color="selectedStudent.is_active ? 'success' : 'error'" variant="tonal" class="font-weight-bold">
                  <v-icon start size="14">{{ selectedStudent.is_active ? 'mdi-check-circle' : 'mdi-close-circle' }}</v-icon>
                  {{ selectedStudent.is_active ? 'حساب مفعل' : 'حساب معطل' }}
                </v-chip>
                <v-chip size="small" :color="selectedStudent.gender === 2 ? 'pink' : 'primary'" variant="tonal" class="font-weight-bold">
                  <v-icon start size="14">{{ selectedStudent.gender === 2 ? 'mdi-gender-female' : 'mdi-gender-male' }}</v-icon>
                  {{ selectedStudent.gender_display || (selectedStudent.gender === 2 ? 'أنثى' : 'ذكر') }}
                </v-chip>
              </div>

              <div class="text-subtitle-2 text-medium-emphasis font-mono mb-2" v-if="selectedStudent.name_en">
                {{ selectedStudent.name_en }}
              </div>

              <div class="d-flex flex-wrap align-center justify-center justify-sm-start gap-2">
                <v-chip size="small" color="primary" variant="outlined" class="font-weight-bold font-mono">
                  <v-icon start size="14">mdi-card-account-details-outline</v-icon>
                  الرقم الأكاديمي: {{ selectedStudent.academic_number || '-' }}
                </v-chip>

                <v-chip size="small" color="indigo" variant="outlined" class="font-weight-bold font-mono" v-if="selectedStudent.student_id">
                  <v-icon start size="14">mdi-identifier</v-icon>
                  معرف الطالب / الرقم الوطني: {{ selectedStudent.student_id }}
                </v-chip>

                <v-chip size="small" :color="getInstitutionTypeColor(selectedStudent.institution_type)" variant="outlined" class="font-weight-bold">
                  <v-icon start size="14">{{ getInstitutionTypeIcon(selectedStudent.institution_type) }}</v-icon>
                  {{ getInstitutionTypeLabel(selectedStudent.institution_type) }}
                </v-chip>
              </div>
            </div>
          </div>
        </v-card>

        <!-- Tabs Navigation -->
        <v-tabs v-model="activeTab" color="primary" density="comfortable" class="mb-4 border-b">
          <v-tab value="personal" class="font-weight-bold">
            <v-icon start size="18">mdi-account-details</v-icon>
            البيانات الشخصية والهوية
          </v-tab>
          <v-tab value="guardian" class="font-weight-bold">
            <v-icon start size="18">mdi-account-child-circle</v-icon>
            ولي الأمر والتواصل
          </v-tab>
          <v-tab value="academic" class="font-weight-bold">
            <v-icon start size="18">mdi-school-outline</v-icon>
            المسار الأكاديمي والتسجيل
          </v-tab>
          <v-tab value="system" class="font-weight-bold">
            <v-icon start size="18">mdi-sync-circle</v-icon>
            بيانات المزامنة والحساب
          </v-tab>
        </v-tabs>

        <v-window v-model="activeTab">
          <!-- ── 1. البيانات الشخصية والهوية ── -->
          <v-window-item value="personal">
            <v-row dense>
              <!-- معرف الطالب / الرقم الوطني -->
              <v-col cols="12" sm="6" md="4">
                <div class="info-card pa-3 rounded-xl border">
                  <div class="text-caption text-medium-emphasis">معرف الطالب / الرقم الوطني (Student ID)</div>
                  <div class="text-body-1 font-weight-bold font-mono text-primary mt-1">
                    {{ selectedStudent.student_id || 'غير مسجل' }}
                  </div>
                </div>
              </v-col>

              <!-- الرقم الأكاديمي -->
              <v-col cols="12" sm="6" md="4">
                <div class="info-card pa-3 rounded-xl border">
                  <div class="text-caption text-medium-emphasis">الرقم الأكاديمي / رقم القيد</div>
                  <div class="text-body-1 font-weight-bold font-mono text-primary mt-1">
                    {{ selectedStudent.academic_number || '-' }}
                  </div>
                </div>
              </v-col>

              <!-- الجنسية -->
              <v-col cols="12" sm="6" md="4">
                <div class="info-card pa-3 rounded-xl border">
                  <div class="text-caption text-medium-emphasis">الجنسية</div>
                  <div class="text-body-1 font-weight-bold mt-1">
                    {{ selectedStudent.nationality_name || '-' }}
                  </div>
                </div>
              </v-col>

              <!-- الدولة ومحل الإقامة -->
              <v-col cols="12" sm="6" md="4">
                <div class="info-card pa-3 rounded-xl border">
                  <div class="text-caption text-medium-emphasis">الدولة ومحل الإقامة</div>
                  <div class="text-body-1 font-weight-bold mt-1">
                    {{ selectedStudent.country_name || '-' }}
                  </div>
                </div>
              </v-col>

              <!-- تاريخ الميلاد -->
              <v-col cols="12" sm="6" md="4">
                <div class="info-card pa-3 rounded-xl border">
                  <div class="text-caption text-medium-emphasis">تاريخ الميلاد</div>
                  <div class="text-body-1 font-weight-bold font-mono mt-1">
                    {{ selectedStudent.birthdate || '-' }}
                    <span v-if="calculatedAge" class="text-caption text-medium-emphasis ms-1">({{ calculatedAge }})</span>
                  </div>
                </div>
              </v-col>

              <!-- مكان الميلاد -->
              <v-col cols="12" sm="6" md="4">
                <div class="info-card pa-3 rounded-xl border">
                  <div class="text-caption text-medium-emphasis">مكان الميلاد</div>
                  <div class="text-body-1 font-weight-bold mt-1">
                    {{ selectedStudent.birth_place || '-' }}
                  </div>
                </div>
              </v-col>

              <!-- الديانة -->
              <v-col cols="12" sm="6" md="4">
                <div class="info-card pa-3 rounded-xl border">
                  <div class="text-caption text-medium-emphasis">الديانة</div>
                  <div class="text-body-1 font-weight-bold mt-1">
                    {{ selectedStudent.religion_name || selectedStudent.religion || 'غير محدد' }}
                  </div>
                </div>
              </v-col>

              <!-- الجنس -->
              <v-col cols="12" sm="6" md="4">
                <div class="info-card pa-3 rounded-xl border">
                  <div class="text-caption text-medium-emphasis">الجنس</div>
                  <div class="text-body-1 font-weight-bold mt-1">
                    {{ selectedStudent.gender_display || (selectedStudent.gender === 2 ? 'أنثى' : 'ذكر') }}
                  </div>
                </div>
              </v-col>

              <!-- العنوان التفصيلي -->
              <v-col cols="12" sm="12" md="4">
                <div class="info-card pa-3 rounded-xl border">
                  <div class="text-caption text-medium-emphasis">العنوان السكني التفصيلي</div>
                  <div class="text-body-1 font-weight-bold mt-1">
                    {{ selectedStudent.address || '-' }}
                  </div>
                </div>
              </v-col>
            </v-row>
          </v-window-item>

          <!-- ── 2. بيانات ولي الأمر والتواصل ── -->
          <v-window-item value="guardian">
            <v-row dense>
              <!-- اسم ولي الأمر -->
              <v-col cols="12" sm="6" md="6">
                <div class="info-card pa-3 rounded-xl border">
                  <div class="text-caption text-medium-emphasis">اسم ولي الأمر</div>
                  <div class="text-body-1 font-weight-bold text-primary mt-1">
                    {{ (selectedStudent.guardian_details && selectedStudent.guardian_details.name) || selectedStudent.parent_name || 'غير مسجل' }}
                  </div>
                </div>
              </v-col>

              <!-- صلة القرابة -->
              <v-col cols="12" sm="6" md="6">
                <div class="info-card pa-3 rounded-xl border">
                  <div class="text-caption text-medium-emphasis">صلة القرابة بولي الأمر</div>
                  <div class="text-body-1 font-weight-bold mt-1">
                    {{ selectedStudent.parent_relation || '-' }}
                  </div>
                </div>
              </v-col>

              <!-- هوية ووظيفة ولي الأمر (عند توفر سجل ولي الأمر المرجعي) -->
              <template v-if="selectedStudent.guardian_details">
                <v-col cols="12" sm="6" md="4">
                  <div class="info-card pa-3 rounded-xl border">
                    <div class="text-caption text-medium-emphasis">هوية ولي الأمر</div>
                    <div class="text-body-1 font-weight-bold font-mono mt-1">
                      {{ selectedStudent.guardian_details.identity_number || '-' }}
                      <span v-if="selectedStudent.guardian_details.identity_type_display" class="text-caption text-medium-emphasis ms-1">
                        ({{ selectedStudent.guardian_details.identity_type_display }})
                      </span>
                    </div>
                  </div>
                </v-col>
                <v-col cols="12" sm="6" md="4">
                  <div class="info-card pa-3 rounded-xl border">
                    <div class="text-caption text-medium-emphasis">هاتف / وظيفة ولي الأمر</div>
                    <div class="text-body-1 font-weight-bold mt-1">
                      {{ selectedStudent.guardian_details.phone_number || '-' }}
                      <span v-if="selectedStudent.guardian_details.job" class="text-caption text-medium-emphasis ms-1">
                        - {{ selectedStudent.guardian_details.job }}
                      </span>
                    </div>
                  </div>
                </v-col>
                <v-col cols="12" sm="6" md="4">
                  <div class="info-card pa-3 rounded-xl border">
                    <div class="text-caption text-medium-emphasis">عنوان ولي الأمر</div>
                    <div class="text-body-1 font-weight-bold mt-1">
                      {{ selectedStudent.guardian_details.address || '-' }}
                    </div>
                  </div>
                </v-col>
              </template>

              <!-- الهاتف المحمول -->
              <v-col cols="12" sm="6" md="6">
                <div class="info-card pa-3 rounded-xl border">
                  <div class="text-caption text-medium-emphasis">رقم هاتف الطالب / الجوال</div>
                  <div class="text-body-1 font-weight-bold font-mono mt-1 d-flex align-center gap-2" dir="ltr">
                    <v-icon size="16" color="teal">mdi-phone</v-icon>
                    <span>{{ selectedStudent.phone_number || '-' }}</span>
                    <custom-btn
                      type="show"
                      :isIcon="true"
                      label="نسخ الرقم"
                      icon="mdi-content-copy"
                      variant="text"
                      v-if="selectedStudent.phone_number"
                      title="نسخ الرقم"
                      :click="() => { copyToClipboard(selectedStudent.phone_number) }"
                    />
                  </div>
                </div>
              </v-col>

              <!-- هاتف المنزل -->
              <v-col cols="12" sm="6" md="6">
                <div class="info-card pa-3 rounded-xl border">
                  <div class="text-caption text-medium-emphasis">هاتف المنزل / الثابت</div>
                  <div class="text-body-1 font-weight-bold font-mono mt-1 d-flex align-center gap-2" dir="ltr">
                    <v-icon size="16" color="primary">mdi-deskphone</v-icon>
                    <span>{{ selectedStudent.home_number || '-' }}</span>
                    <custom-btn
                      type="show"
                      :isIcon="true"
                      label="نسخ الرقم"
                      icon="mdi-content-copy"
                      variant="text"
                      v-if="selectedStudent.home_number"
                      title="نسخ الرقم"
                      :click="() => { copyToClipboard(selectedStudent.home_number) }"
                    />
                  </div>
                </div>
              </v-col>

              <!-- المحافظة -->
              <v-col cols="12" sm="6" md="6">
                <div class="info-card pa-3 rounded-xl border">
                  <div class="text-caption text-medium-emphasis">المحافظة</div>
                  <div class="text-body-1 font-weight-bold mt-1">
                    {{ selectedStudent.governorate_name || '-' }}
                  </div>
                </div>
              </v-col>

              <!-- المديرية -->
              <v-col cols="12" sm="6" md="6">
                <div class="info-card pa-3 rounded-xl border">
                  <div class="text-caption text-medium-emphasis">المديرية</div>
                  <div class="text-body-1 font-weight-bold mt-1">
                    {{ selectedStudent.directorate_name || '-' }}
                  </div>
                </div>
              </v-col>
            </v-row>
          </v-window-item>

          <!-- ── 3. المسار الأكاديمي والتسجيل ── -->
          <v-window-item value="academic">
            <v-row dense>
              <!-- نوع المؤسسة -->
              <v-col cols="12" sm="6" md="4">
                <div class="info-card pa-3 rounded-xl border">
                  <div class="text-caption text-medium-emphasis">نوع المنظومة التعليمية</div>
                  <div class="text-body-1 font-weight-bold mt-1">
                    {{ getInstitutionTypeLabel(selectedStudent.institution_type) }}
                  </div>
                </div>
              </v-col>

              <!-- المؤسسة التعليمية -->
              <v-col cols="12" sm="6" md="8">
                <div class="info-card pa-3 rounded-xl border">
                  <div class="text-caption text-medium-emphasis">اسم المدرسة / المؤسسة التعليمية</div>
                  <div class="text-body-1 font-weight-bold text-primary mt-1">
                    {{ selectedStudent.organization_name || '-' }}
                  </div>
                </div>
              </v-col>

              <!-- المركز الامتحاني -->
              <v-col cols="12" sm="6" md="6">
                <div class="info-card pa-3 rounded-xl border">
                  <div class="text-caption text-medium-emphasis">المركز الامتحاني</div>
                  <div class="text-body-1 font-weight-bold text-teal mt-1">
                    {{ selectedStudent.exam_center_name || '-' }}
                    <span v-if="selectedStudent.exam_center_code" class="text-caption font-mono text-medium-emphasis ms-1">
                      ({{ selectedStudent.exam_center_code }})
                    </span>
                  </div>
                </div>
              </v-col>

              <!-- رقم الجلوس واللجنة -->
              <v-col cols="12" sm="6" md="6">
                <div class="info-card pa-3 rounded-xl border">
                  <div class="text-caption text-medium-emphasis">رقم الجلوس واللجنة الحالية</div>
                  <div class="text-body-1 font-weight-bold font-mono mt-1">
                    {{ selectedStudent.current_seat_number || '-' }}
                    <span v-if="selectedStudent.current_committee_name" class="text-caption text-medium-emphasis ms-2">
                      ({{ selectedStudent.current_committee_name }})
                    </span>
                  </div>
                </div>
              </v-col>

              <!-- التصنيف والقيد الأكاديمي -->
              <v-col cols="12" sm="12" md="12">
                <div class="info-card pa-3 rounded-xl border">
                  <div class="text-caption text-medium-emphasis">القيد والتصنيف الأكاديمي التفصيلي</div>
                  <div class="text-body-1 font-weight-bold mt-1">
                    {{ selectedStudent.academic_info || '-' }}
                  </div>
                  <!-- تفاصيل تخصصية إضافية للجامعات والمعاهد -->
                  <div class="d-flex flex-wrap gap-2 mt-2" v-if="selectedStudent.institution_type === 'university'">
                    <v-chip size="small" variant="tonal" color="indigo" v-if="selectedStudent.university_college_name">
                      الكلية: {{ selectedStudent.university_college_name }}
                    </v-chip>
                    <v-chip size="small" variant="tonal" color="indigo" v-if="selectedStudent.university_department_name">
                      القسم: {{ selectedStudent.university_department_name }}
                    </v-chip>
                    <v-chip size="small" variant="tonal" color="indigo" v-if="selectedStudent.university_specialization_name">
                      التخصص: {{ selectedStudent.university_specialization_name }}
                    </v-chip>
                    <v-chip size="small" variant="tonal" color="indigo" v-if="selectedStudent.university_level_name">
                      المستوى: {{ selectedStudent.university_level_name }}
                    </v-chip>
                  </div>
                  <div class="d-flex flex-wrap gap-2 mt-2" v-if="selectedStudent.institution_type === 'institute'">
                    <v-chip size="small" variant="tonal" color="amber-darken-3" v-if="selectedStudent.institute_field_name">
                      المجال: {{ selectedStudent.institute_field_name }}
                    </v-chip>
                    <v-chip size="small" variant="tonal" color="amber-darken-3" v-if="selectedStudent.institute_education_system_name">
                      النظام: {{ selectedStudent.institute_education_system_name }}
                    </v-chip>
                    <v-chip size="small" variant="tonal" color="amber-darken-3" v-if="selectedStudent.institute_specialization_name">
                      التخصص: {{ selectedStudent.institute_specialization_name }}
                    </v-chip>
                    <v-chip size="small" variant="tonal" color="amber-darken-3" v-if="selectedStudent.institute_level_name">
                      المستوى: {{ selectedStudent.institute_level_name }}
                    </v-chip>
                  </div>
                </div>
              </v-col>

              <!-- سنة التسجيل -->
              <v-col cols="12" sm="6" md="6">
                <div class="info-card pa-3 rounded-xl border">
                  <div class="text-caption text-medium-emphasis">سنة / تاريخ التسجيل الأكاديمي</div>
                  <div class="text-body-1 font-weight-bold mt-1">
                    {{ selectedStudent.registration_year_name || 'غير محدد' }}
                  </div>
                </div>
              </v-col>

              <!-- نموذج التسجيل -->
              <v-col cols="12" sm="6" md="6">
                <div class="info-card pa-3 rounded-xl border">
                  <div class="text-caption text-medium-emphasis">استمارة / نموذج التسجيل</div>
                  <div class="mt-1" v-if="selectedStudent.registration_form">
                    <v-btn
                      size="small"
                      color="primary"
                      variant="tonal"
                      prepend-icon="mdi-file-document-outline"
                      :href="getImageUrl(selectedStudent.registration_form)"
                      target="_blank"
                    >
                      عرض وتنزيل الاستمارة
                    </v-btn>
                  </div>
                  <div v-else class="text-body-2 text-medium-emphasis mt-1">
                    لم يتم إرفاق نموذج تسجيل
                  </div>
                </div>
              </v-col>
            </v-row>
          </v-window-item>

          <!-- ── 4. بيانات المزامنة والحساب ── -->
          <v-window-item value="system">
            <v-row dense>
              <!-- كلمة المرور الأولية غير المشفرة -->
              <v-col cols="12" sm="6" md="6">
                <div class="info-card pa-3 rounded-xl border">
                  <div class="text-caption text-medium-emphasis d-flex align-center justify-space-between">
                    <span>كلمة المرور الأولية (المهيأة عبر المزامنة)</span>
                    <v-chip size="x-small" color="warning" variant="tonal">سرية</v-chip>
                  </div>
                  <div class="d-flex align-center gap-2 mt-1">
                    <span class="font-mono font-weight-bold text-body-1">
                      {{ showPlainPassword ? (selectedStudent.plain_password || 'غير محددة') : '••••••••' }}
                    </span>
                    <custom-btn
                      type="show"
                      :isIcon="true"
                      :label="showPlainPassword ? 'إخفاء' : 'إظهار'"
                      :icon="showPlainPassword ? 'mdi-eye-off' : 'mdi-eye'"
                      variant="text"
                      :title="showPlainPassword ? 'إخفاء' : 'إظهار'"
                      :click="() => { showPlainPassword = !showPlainPassword }"
                    />
                    <custom-btn
                      type="show"
                      :isIcon="true"
                      label="نسخ كلمة المرور"
                      icon="mdi-content-copy"
                      variant="text"
                      v-if="selectedStudent.plain_password"
                      title="نسخ كلمة المرور"
                      :click="() => { copyToClipboard(selectedStudent.plain_password) }"
                    />
                  </div>
                </div>
              </v-col>

              <!-- نظام المصدر -->
              <v-col cols="12" sm="6" md="6">
                <div class="info-card pa-3 rounded-xl border">
                  <div class="text-caption text-medium-emphasis">نظام المصدر / جهة المزامنة</div>
                  <div class="text-body-1 font-weight-bold mt-1">
                    {{ selectedStudent.source_system || 'نظام الكنترول المركزي' }}
                  </div>
                </div>
              </v-col>

              <!-- معرّف السجل بالمصدر -->
              <v-col cols="12" sm="6" md="4">
                <div class="info-card pa-3 rounded-xl border">
                  <div class="text-caption text-medium-emphasis">معرف السجل بنظام المصدر (Portal ID)</div>
                  <div class="text-body-1 font-weight-bold font-mono mt-1">
                    {{ selectedStudent.portal_id || 'غير متوفر' }}
                  </div>
                </div>
              </v-col>

              <!-- تاريخ آخر مزامنة -->
              <v-col cols="12" sm="6" md="4">
                <div class="info-card pa-3 rounded-xl border">
                  <div class="text-caption text-medium-emphasis">تاريخ آخر مزامنة</div>
                  <div class="text-body-1 font-weight-bold font-mono mt-1">
                    {{ selectedStudent.last_synced_at ? formatDate(selectedStudent.last_synced_at) : 'لم تتم مزامنة سابقة' }}
                  </div>
                </div>
              </v-col>

              <!-- تاريخ الإنشاء في النظام -->
              <v-col cols="12" sm="6" md="4">
                <div class="info-card pa-3 rounded-xl border">
                  <div class="text-caption text-medium-emphasis">تاريخ إنشاء السجل</div>
                  <div class="text-body-1 font-weight-bold font-mono mt-1">
                    {{ selectedStudent.created_at ? formatDate(selectedStudent.created_at) : '-' }}
                  </div>
                </div>
              </v-col>
            </v-row>
          </v-window-item>
        </v-window>

        <!-- Dialog Actions Footer -->
        <div class="d-flex align-center justify-end gap-2 mt-6 pt-4 border-t">
          <custom-btn
            type="show"
            label="تعديل بيانات الطالب"
            icon="mdi-pencil-outline"
            color="primary"
            variant="tonal"
            class="font-weight-bold px-4"
            :click="editStudentFromDetails"
          />
          <custom-btn
            type="show"
            label="إغلاق"
            icon="mdi-close"
            color="secondary"
            variant="outlined"
            class="font-weight-bold px-4"
            :click="() => { detailsDialog = false }"
          />
        </div>
      </div>
    </custom-dialog>

    <!-- ── ديالوج تأكيد الحذف ── -->
    <custom-dialog
      v-model="deleteConfirmDialog"
      width="460"
      height="auto"
      title="تأكيد حذف سجل الطالب"
    >
      <div class="pa-4 text-center">
        <v-avatar size="64" color="error-lighten-4" class="mb-3">
          <v-icon size="36" color="error">mdi-alert-outline</v-icon>
        </v-avatar>
        <div class="text-subtitle-1 font-weight-bold mb-2">هل أنت متأكد من رغبتك في حذف هذا الطالب؟</div>
        <div class="text-body-2 text-medium-emphasis mb-4" v-if="studentToDelete">
          {{ studentToDelete.name_ar }} (رقم القيد: {{ studentToDelete.academic_number || '-' }})
        </div>
        <div class="d-flex justify-center gap-2">
          <custom-btn
            type="show"
            label="نعم، حذف"
            icon="mdi-delete-outline"
            color="error"
            variant="flat"
            :loading="deletingLoading"
            class="font-weight-bold px-5"
            :click="executeDeleteStudent"
          />
          <custom-btn
            type="show"
            label="إلغاء"
            icon="mdi-close"
            color="secondary"
            variant="tonal"
            :click="() => { deleteConfirmDialog = false }"
          />
        </div>
      </div>
    </custom-dialog>
  </div>
</template>

<script>
import AddStudents from './AddStudents.vue';
import QuickEditStudentDialog from './QuickEditStudentDialog.vue';

export default {
  name: 'StudentsView',
  components: {
    AddStudents,
    QuickEditStudentDialog,
  },
  data() {
    return {
      data: {},
      items: { count: 0, results: [] },
      drawer: false,
      editDialog: false,
      editStudentData: null,
      loading: false,
      url: "api/academic/students/",

      // ── الديالوج الشامل لعرض تفاصيل الطالب (زر العين) ──
      detailsDialog: false,
      selectedStudent: null,
      activeTab: 'personal',
      showPlainPassword: false,

      // ── تأكيد الحذف ──
      deleteConfirmDialog: false,
      studentToDelete: null,
      deletingLoading: false,

      // ── إحصائيات سريعة للبطاقات ──
      statsCounts: {
        university: 0,
        school: 0,
        institute: 0,
      },

      // ── فلاتر الهيكلية والمؤسسة ──
      filterInstitutionType: 'school',
      filterGovernorate: null,
      filterDirectorate: null,
      filterOrganization: null,
      filterGender: null,
      filterActive: null,
      filterReligion: null,
      filterClassification: null,

      // ── فلاتر المدارس ──
      filterStage: null,
      filterClassTrack: null,
      filterExamCenter: null,

      // ── فلاتر الجامعات ──
      filterCollege: null,
      filterDepartment: null,
      filterSpecialization: null,
      filterEducationalLevel: null,

      // ── فلاتر المعاهد ──
      filterInstituteField: null,
      filterInstituteEducationSystem: null,
      filterInstituteSpecialization: null,
      filterInstituteLevel: null,

      genderOptions: [
        { text: "الكل", value: null },
        { text: "ذكور فقط", value: 1 },
        { text: "إناث فقط", value: 2 },
      ],
      activeOptions: [
        { text: "الكل", value: null },
        { text: "مفعل فقط", value: true },
        { text: "معطل فقط", value: false },
      ],
    };
  },
  computed: {
    isSchoolFilter() {
      return this.filterInstitutionType === 'school';
    },
    isOrgDisabled() {
      if (this.isSchoolFilter) {
        return !this.filterGovernorate || !this.filterDirectorate;
      }
      return !this.filterGovernorate;
    },
    orgFieldLabel() {
      if (this.filterInstitutionType === 'university') return 'الكلية / الجامعة';
      if (this.filterInstitutionType === 'institute') return 'المعهد / المركز التدريبي';
      return 'المدرسة التعليمية';
    },
    orgPlaceholder() {
      if (this.filterInstitutionType === 'university') {
        return this.filterGovernorate ? 'اختر الكلية / الجامعة' : 'اختر المحافظة أولاً...';
      }
      if (this.filterInstitutionType === 'institute') {
        return this.filterGovernorate ? 'اختر المعهد / المركز التدريبي' : 'اختر المحافظة أولاً...';
      }
      if (!this.filterGovernorate) return 'اختر المحافظة أولاً...';
      if (!this.filterDirectorate) return 'اختر المديرية أولاً...';
      return 'اختر المدرسة';
    },
    orgParam() {
      return {
        institution_type: this.filterInstitutionType || 'school',
        governorate: this.filterGovernorate || undefined,
        directorate: this.filterDirectorate || undefined,
      };
    },
    headers() {
      const inst = this.filterInstitutionType || 'school';

      // ── 1. الأعمدة الأساسية الظاهرة افتراضياً حسب القطاع ──
      const baseVisible = [
        { title: "صورة الطالب", key: "student_image", align: "center", width: "80px", sortable: false, show: true },
        { title: "الرقم الأكاديمي", key: "academic_number", sortable: true, show: true },
        { title: "اسم الطالب", key: "name_ar", sortable: true, show: true },
        { title: "الجنس", key: "gender_display", align: "center", show: true },
      ];

      let sectorCols = [];
      if (inst === 'university') {
        sectorCols = [
          { title: "الجامعة", key: "organization_name", show: true },
          { title: "الكلية", key: "university_college_name", show: true },
          { title: "التخصص الجامعي", key: "university_specialization_name", show: true },
          { title: "المستوى الجامعي", key: "university_level_name", align: "center", show: true },
          { title: "القسم الأكاديمي", key: "university_department_name", show: false },
          { title: "المركز الامتحاني", key: "exam_center_name", show: false },
          { title: "رقم الجلوس", key: "current_seat_number", align: "center", show: false },
        ];
      } else if (inst === 'institute') {
        sectorCols = [
          { title: "المعهد", key: "organization_name", show: true },
          { title: "المجال المهني", key: "institute_field_name", show: true },
          { title: "التخصص المهني", key: "institute_specialization_name", show: true },
          { title: "المستوى التدريبي", key: "institute_level_name", align: "center", show: true },
          { title: "النظام التعليمي", key: "institute_education_system_name", show: false },
          { title: "المركز الامتحاني", key: "exam_center_name", show: false },
          { title: "رقم الجلوس", key: "current_seat_number", align: "center", show: false },
        ];
      } else {
        sectorCols = [
          { title: "الصف والمسار", key: "class_track_name", show: true },
          { title: "المدرسة", key: "organization_name", show: true },
          { title: "المركز الامتحاني", key: "exam_center_name", show: true },
          { title: "رقم الجلوس", key: "current_seat_number", align: "center", show: true },
          { title: "المرحلة الدراسية", key: "stage_name", align: "center", show: false },
        ];
      }

      // ── 2. الحقول الإضافية (مخفية افتراضياً وتظهر من زر العين) ──
      const extraHidden = [
        { title: "معرف الطالب / الرقم الوطني", key: "student_id", sortable: true, show: false },
        { title: "معرف الكنترول", key: "control_id", sortable: true, show: false },
        { title: "الاسم بالإنجليزية", key: "name_en", show: false },
        { title: "تصنيفات الطالب", key: "classification_details", show: false },
        { title: "تاريخ الميلاد", key: "birthdate", align: "center", show: false },
        { title: "مكان الميلاد", key: "birth_place", show: false },
        { title: "الجنسية", key: "nationality_name", show: false },
        { title: "الدولة", key: "country_name", show: false },
        { title: "الديانة", key: "religion_name", align: "center", show: false },
        { title: "رقم الهاتف", key: "phone_number", align: "center", show: false },
        { title: "هاتف المنزل", key: "home_number", align: "center", show: false },
        { title: "العنوان", key: "address", show: false },
        { title: "ولي الأمر", key: "parent_name", show: false },
        { title: "صلة القرابة", key: "parent_relation", align: "center", show: false },
        { title: "هاتف ولي الأمر", key: "guardian_phone", align: "center", show: false },
        { title: "المحافظة", key: "governorate_name", show: false },
        { title: "المديرية", key: "directorate_name", show: false },
        { title: "اللجنة الامتحانية", key: "current_committee_name", show: false },
        { title: "سنة التسجيل", key: "registration_year_name", align: "center", show: false },
        { title: "مصدر البيانات", key: "source_system", show: false },
        { title: "معرف المصدر (Portal ID)", key: "portal_id", align: "center", show: false },
        { title: "تاريخ الإنشاء", key: "created_at", align: "center", show: false },
      ];

      return [
        ...baseVisible,
        ...sectorCols,
        { title: "الحالة", key: "is_active", align: "center", show: true },
        ...extraHidden,
      ];
    },
    calculatedAge() {
      if (!this.selectedStudent?.birthdate) return null;
      try {
        const birth = new Date(this.selectedStudent.birthdate);
        const now = new Date();
        let years = now.getFullYear() - birth.getFullYear();
        const m = now.getMonth() - birth.getMonth();
        if (m < 0 || (m === 0 && now.getDate() < birth.getDate())) {
          years--;
        }
        return years > 0 ? `${years} سنة` : null;
      } catch (e) {
        return null;
      }
    },
  },
  methods: {
    async fetchSummaryStats() {
      try {
        const res = await this.$axios.get(this.url, { params: { page_size: 100 } });
        const list = res.data?.results || [];
        this.statsCounts = {
          university: list.filter(s => s.institution_type === 'university').length,
          school: list.filter(s => s.institution_type === 'school').length,
          institute: list.filter(s => s.institution_type === 'institute').length,
        };
      } catch (err) {
        console.error('Error fetching students stats:', err);
      }
    },

    async getData(params = this.$params) {
      this.loading = true;
      const queryParams = {
        ...(params?.params || params || {}),
      };

      queryParams.institution_type = this.filterInstitutionType || 'school';
      if (this.filterGovernorate) queryParams.governorate = this.filterGovernorate;
      if (this.filterDirectorate) queryParams.directorate = this.filterDirectorate;
      if (this.filterOrganization) queryParams.organization = this.filterOrganization;
      if (this.filterGender) queryParams.gender = this.filterGender;
      if (this.filterActive !== null && this.filterActive !== undefined) queryParams.is_active = this.filterActive;
      if (this.filterReligion) queryParams.religion_fk = this.filterReligion;
      if (this.filterClassification) queryParams.classifications = this.filterClassification;

      // School params
      if (this.filterInstitutionType === 'school') {
        if (this.filterStage) queryParams.stage = this.filterStage;
        if (this.filterClassTrack) queryParams.class_track = this.filterClassTrack;
      }
      if (this.filterExamCenter) queryParams.exam_center = this.filterExamCenter;

      // University params
      if (this.filterInstitutionType === 'university') {
        if (this.filterCollege) queryParams.college = this.filterCollege;
        if (this.filterDepartment) queryParams.department = this.filterDepartment;
        if (this.filterSpecialization) queryParams.specialization = this.filterSpecialization;
        if (this.filterEducationalLevel) queryParams.educational_level = this.filterEducationalLevel;
      }

      // Institute params
      if (this.filterInstitutionType === 'institute') {
        if (this.filterInstituteField) queryParams.institute_field = this.filterInstituteField;
        if (this.filterInstituteEducationSystem) queryParams.institute_education_system = this.filterInstituteEducationSystem;
        if (this.filterInstituteSpecialization) queryParams.institute_specialization = this.filterInstituteSpecialization;
        if (this.filterInstituteLevel) queryParams.institute_level = this.filterInstituteLevel;
      }

      try {
        const response = await this.$axios.get(this.url, { params: queryParams });
        this.items = response.data;
      } catch (err) {
        this.items = { count: 0, results: [] };
      } finally {
        this.loading = false;
      }
    },

    onInstitutionTypeChange(val) {
      const next = val || 'school';
      if (this.filterInstitutionType === next) return;
      this.filterInstitutionType = next;
      this.filterOrganization = null;
      this.filterDirectorate = null;
      this.filterStage = null;
      this.filterClassTrack = null;
      this.filterExamCenter = null;
      this.filterCollege = null;
      this.filterDepartment = null;
      this.filterSpecialization = null;
      this.filterEducationalLevel = null;
      this.filterInstituteField = null;
      this.filterInstituteEducationSystem = null;
      this.filterInstituteSpecialization = null;
      this.filterInstituteLevel = null;
      this.applyFilters();
    },

    onGovernorateChange(val) {
      this.filterGovernorate = val;
      this.filterDirectorate = null;
      this.filterOrganization = null;
    },

    onDirectorateChange(val) {
      this.filterDirectorate = val;
      this.filterOrganization = null;
    },

    onStageChange(val) {
      this.filterStage = val;
      this.filterClassTrack = null;
    },

    onCollegeChange(val) {
      this.filterCollege = val;
      this.filterDepartment = null;
      this.filterSpecialization = null;
    },

    onDepartmentChange(val) {
      this.filterDepartment = val;
      this.filterSpecialization = null;
    },

    onInstituteFieldChange(val) {
      this.filterInstituteField = val;
      this.filterInstituteEducationSystem = null;
      this.filterInstituteSpecialization = null;
    },

    applyFilters() {
      if (this.$refs.table) {
        this.$refs.table.params.page = 1;
        this.$refs.table.fetchData();
      } else {
        this.getData();
      }
    },

    resetFilters() {
      if (!this.filterInstitutionType) {
        this.filterInstitutionType = 'school';
      }
      this.filterGovernorate = null;
      this.filterDirectorate = null;
      this.filterOrganization = null;
      this.filterGender = null;
      this.filterActive = null;
      this.filterReligion = null;
      this.filterClassification = null;

      this.filterStage = null;
      this.filterClassTrack = null;
      this.filterExamCenter = null;
      this.filterCollege = null;
      this.filterDepartment = null;
      this.filterSpecialization = null;
      this.filterEducationalLevel = null;
      this.filterInstituteField = null;
      this.filterInstituteEducationSystem = null;
      this.filterInstituteSpecialization = null;
      this.filterInstituteLevel = null;

      if (this.$refs.table) {
        this.$refs.table.params.search = "";
        this.$refs.table.params.page = 1;
        this.$refs.table.fetchData();
      } else {
        this.getData();
      }
    },

    createStudent() {
      this.data = { is_active: true, gender: 1, classifications: [] };
      this.drawer = true;
    },

    editItem(itemData) {
      this.editStudentData = { ...itemData };
      this.editDialog = true;
    },

    // ── فتح نافذة التفاصيل الشاملة (زر العين) ──
    openStudentDetailsModal(student) {
      this.selectedStudent = student;
      this.activeTab = 'personal';
      this.showPlainPassword = false;
      this.detailsDialog = true;
    },

    editStudentFromDetails() {
      if (this.selectedStudent) {
        const itemToEdit = { ...this.selectedStudent };
        this.detailsDialog = false;
        this.editItem(itemToEdit);
      }
    },

    // ── تأكيد وحذف الطالب ──
    confirmDeleteStudent(item) {
      this.studentToDelete = item;
      this.deleteConfirmDialog = true;
    },

    async executeDeleteStudent() {
      if (!this.studentToDelete) return;
      this.deletingLoading = true;
      try {
        await this.$axios.delete(`${this.url}${this.studentToDelete.id}/`);
        this.deleteConfirmDialog = false;
        this.studentToDelete = null;
        this.getData();
      } catch (err) {
        console.error('Error deleting student:', err);
      } finally {
        this.deletingLoading = false;
      }
    },

    // ── Helpers ──
    getImageUrl(path) {
      if (!path) return '';
      if (this.$fix_image_url) return this.$fix_image_url(path);
      if (path.startsWith('http://') || path.startsWith('https://')) return path;
      const base = (this.setting?.url || this.$settings?.url || this.$base_url || 'http://localhost:5001').replace(/\/+$/, '');
      return `${base}/${path.replace(/^\/+/, '')}`;
    },

    getInstitutionTypeLabel(type) {
      if (type === 'university') return 'تعليم جامعي';
      if (type === 'institute') return 'معاهد وتدريب مهني';
      return 'تعليم مدرسي';
    },

    getInstitutionTypeColor(type) {
      if (type === 'university') return 'indigo';
      if (type === 'institute') return 'amber-darken-3';
      return 'teal';
    },

    getInstitutionTypeIcon(type) {
      if (type === 'university') return 'mdi-domain';
      if (type === 'institute') return 'mdi-tools';
      return 'mdi-school';
    },

    formatDate(val) {
      if (!val) return '-';
      try {
        const d = new Date(val);
        return d.toLocaleDateString('ar-EG', { year: 'numeric', month: 'short', day: 'numeric', hour: '2-digit', minute: '2-digit' });
      } catch (e) {
        return val;
      }
    },

    copyToClipboard(text) {
      if (!text) return;
      if (navigator.clipboard && navigator.clipboard.writeText) {
        navigator.clipboard.writeText(String(text));
        if (this.$toast?.success) {
          this.$toast.success('تم النسخ إلى الحافظة');
        }
      }
    },
  },
};
</script>

<style scoped>
.students-master-view {
  animation: fadeIn 0.3s ease-in-out;
  padding: 16px;
}

.main-card {
  background: rgb(var(--v-theme-surface)) !important;
  border: 1px solid rgba(var(--v-border-color), 0.12);
  box-shadow: 0 4px 15px rgba(0, 0, 0, 0.03);
}

.sector-tabs-card {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  background: rgb(var(--v-theme-surface));
  border: 1px solid rgba(var(--v-border-color), 0.14);
  border-radius: 14px;
  overflow: hidden;
  box-shadow: 0 2px 10px rgba(15, 23, 42, 0.04);
}

.sector-tab-item {
  position: relative;
  display: flex;
  align-items: center;
  justify-content: center;
  gap: 12px;
  padding: 14px 18px;
  border: none;
  background: transparent;
  cursor: pointer;
  text-align: start;
  transition: background-color 0.2s ease, color 0.2s ease;
}

.sector-tab-item + .sector-tab-item {
  border-inline-start: 1px solid rgba(var(--v-border-color), 0.1);
}

.sector-tab-item::after {
  content: '';
  position: absolute;
  inset-inline: 0;
  bottom: 0;
  height: 3px;
  background: rgb(var(--v-theme-primary));
  opacity: 0;
  transition: opacity 0.2s ease;
}

.sector-tab-item:hover:not(.is-active) {
  background: rgba(var(--v-theme-primary), 0.03);
}

.sector-tab-item.is-active {
  background: rgba(var(--v-theme-primary), 0.06);
}

.sector-tab-item.is-active::after {
  opacity: 1;
}

.sector-tab-icon {
  width: 38px;
  height: 38px;
  border-radius: 10px;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  flex-shrink: 0;
  background: rgba(var(--v-theme-on-surface), 0.05);
  color: rgba(var(--v-theme-on-surface), 0.62);
  transition: background-color 0.2s ease, color 0.2s ease;
}

.sector-tab-item.is-active .sector-tab-icon {
  background: rgba(var(--v-theme-primary), 0.14);
  color: rgb(var(--v-theme-primary));
}

.sector-tab-text {
  display: flex;
  flex-direction: column;
  min-width: 0;
}

.sector-tab-title {
  font-size: 0.92rem;
  font-weight: 700;
  color: rgba(var(--v-theme-on-surface), 0.82);
  line-height: 1.3;
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}

.sector-tab-item.is-active .sector-tab-title {
  color: rgb(var(--v-theme-primary));
}

.sector-tab-sub {
  font-size: 0.74rem;
  font-weight: 500;
  color: rgba(var(--v-theme-on-surface), 0.52);
  margin-top: 2px;
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}

@media (max-width: 768px) {
  .sector-tabs-card {
    grid-template-columns: 1fr;
  }
  .sector-tab-item {
    justify-content: flex-start;
  }
  .sector-tab-item + .sector-tab-item {
    border-inline-start: none;
    border-top: 1px solid rgba(var(--v-border-color), 0.1);
  }
}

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

.gap-1 { gap: 4px; }
.gap-2 { gap: 8px; }
.gap-3 { gap: 12px; }
.gap-4 { gap: 16px; }

.cursor-pointer {
  cursor: pointer;
}

@keyframes fadeIn {
  from { opacity: 0; transform: translateY(6px); }
  to { opacity: 1; transform: translateY(0); }
}
</style>