<template>
  <div class="students-master-view">
    <!-- Add Student Dialog & Quick Edit Student Dialog -->
    <add-students v-model="drawer" :data="data" :getData="getData" />
    <quick-edit-student-dialog v-model="editDialog" :student="editStudentData" :getData="getData" />

    <!-- ── Comprehensive Filters Bar ── -->
    <v-form ref="filterForm" @submit.prevent="applyFilters">
    <filter-fields label="خيارات التصفية الأكاديمية والهرمية لسجلات الطلاب" class="main-card border-0 pa-4 rounded-2xl mb-6 elevation-1">
      <v-row dense class="align-start">
        <!-- 1. نوع المؤسسة التعليمية (قائمة منسدلة: مدارس / جامعات / معاهد) -->
        <auto-list
          v-model="filterInstitutionType"
          name="LocalTextOption"
          :objects="institutionTypeOptions"
          placeholder="نوع المؤسسة التعليمية"
          label="نوع المؤسسة التعليمية"
          icon="domain"
          cols="3"
          :add="false"
          :clearable="false"
          :rules="[$required]"
          hide-details="auto"
          @update:model-value="onInstitutionTypeChange"
        />

        <!-- 2. المحافظة والمديرية والمؤسسة التعليمية -->
        <auto-list
          v-model="filterGovernorate"
          name="LocalTextOption"
          :objects="governorateOptions"
          placeholder="المحافظة"
          label="المحافظة"
          icon="map-marker-outline"
          cols="3"
          :add="false"
          :rules="[$required]"
          hide-details="auto"
          @update:model-value="onGovernorateChange"
        />

        <!-- المديرية: تظهر فقط للمدارس -->
        <auto-list
          v-if="isSchoolFilter"
          v-model="filterDirectorate"
          name="Directorate"
          :param="isRealGovernorate ? filterGovernorate : undefined"
          :placeholder="isRealGovernorate ? 'اختر المديرية التابعة' : 'اختر محافظة محددة أولاً'"
          label="المديرية"
          cols="3"
          :add="false"
          :disabled="!isRealGovernorate"
          hide-details="auto"
          @update:model-value="onDirectorateChange"
        />

        <auto-list
          v-model="filterOrganization"
          name="Organization"
          :param="orgParam"
          :placeholder="orgPlaceholder"
          :label="orgFieldLabel"
          cols="3"
          :add="false"
          :disabled="isOrgDisabled"
          hide-details="auto"
        />

        <!-- ── 4. التصنيف الأكاديمي التخصصي المشروط ── -->
        <!-- أ. فلاتر المدارس -->
        <template v-if="filterInstitutionType === 'school'">
          <auto-list
            v-model="filterStage"
            name="Stage"
            placeholder="المرحلة الدراسية"
            label="المرحلة الدراسية"
            cols="3"
            :add="false"
            hide-details="auto"
            @update:model-value="onStageChange"
          />

          <auto-list
            v-model="filterClassTrack"
            name="ClassTrackByStage"
            :param="filterStage"
            :placeholder="filterStage ? 'الصف والمسار' : 'اختر المرحلة أولاً'"
            label="الصف والمسار الدراسي"
            cols="3"
            :add="false"
            :disabled="!filterStage"
            hide-details="auto"
          />

          <auto-list
            v-model="filterExamCenter"
            name="ExamCenter"
            :param="{ governorate: isRealGovernorate ? filterGovernorate : undefined, directorate: filterDirectorate || undefined }"
            placeholder="المركز الامتحاني"
            label="المركز الامتحاني"
            cols="3"
            :add="false"
            hide-details="auto"
          />
        </template>

        <!-- ب. فلاتر الجامعات -->
        <template v-if="filterInstitutionType === 'university'">
          <auto-list
            v-model="filterCollege"
            name="College"
            placeholder="الكلية الجامعية"
            label="الكلية الجامعية"
            cols="3"
            :add="false"
            hide-details="auto"
            @update:model-value="onCollegeChange"
          />

          <auto-list
            v-model="filterDepartment"
            name="DepartmentByCollege"
            :param="filterCollege"
            :placeholder="filterCollege ? 'القسم الأكاديمي' : 'اختر الكلية أولاً'"
            label="القسم الأكاديمي"
            cols="3"
            :add="false"
            :disabled="!filterCollege"
            hide-details="auto"
            @update:model-value="onDepartmentChange"
          />

          <auto-list
            v-model="filterSpecialization"
            name="Specialization"
            :param="filterDepartment || filterCollege"
            :placeholder="filterCollege ? 'التخصص والبرنامج' : 'اختر الكلية أو القسم أولاً'"
            label="التخصص والبرنامج"
            cols="3"
            :add="false"
            :disabled="!filterCollege && !filterDepartment"
            hide-details="auto"
          />

          <auto-list
            v-model="filterEducationalLevel"
            name="EducationalLevels"
            placeholder="المستوى والدرجة الجامعية"
            label="المستوى والدرجة الجامعية"
            cols="3"
            :add="false"
            hide-details="auto"
          />
        </template>

        <!-- ج. فلاتر المعاهد -->
        <template v-if="filterInstitutionType === 'institute'">
          <auto-list
            v-model="filterInstituteField"
            name="InstituteField"
            placeholder="المجال المهني / التقني"
            label="المجال المهني / التقني"
            cols="3"
            :add="false"
            hide-details="auto"
            @update:model-value="onInstituteFieldChange"
          />

          <auto-list
            v-model="filterInstituteEducationSystem"
            name="InstituteEducationSystem"
            :param="filterInstituteField"
            placeholder="نظام التعليم والتدريب"
            label="نظام التعليم والتدريب"
            cols="3"
            :add="false"
            :disabled="!filterInstituteField"
            hide-details="auto"
          />

          <auto-list
            v-model="filterInstituteSpecialization"
            name="InstituteSpecialization"
            :param="filterInstituteEducationSystem || filterInstituteField"
            :placeholder="filterInstituteField ? 'التخصص المهني' : 'اختر المجال أولاً'"
            label="التخصص المهني"
            cols="3"
            :add="false"
            :disabled="!filterInstituteField"
            hide-details="auto"
          />

          <auto-list
            v-model="filterInstituteLevel"
            name="InstituteLevel"
            placeholder="المستوى التدريبي"
            label="المستوى التدريبي"
            cols="3"
            :add="false"
            hide-details="auto"
          />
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
          hide-details="auto"
        />

        <auto-list
          v-model="filterActive"
          name="LocalTextOption"
          :objects="activeOptions"
          cols="3"
          label="حالة التفعيل"
          icon="check-circle-outline"
          :add="false"
          hide-details="auto"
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
    </v-form>

    <!-- Subtle Guidance Strip (before filtering) -->
    <v-alert
      v-if="!hasAppliedFilter"
      type="info"
      variant="tonal"
      density="compact"
      border="start"
      icon="mdi-information-outline"
      class="mb-4 rounded-xl text-body-2"
    >
      حدّد <strong>المحافظة</strong> (أو اختر <strong>«الكل»</strong>) ثم اضغط <strong>«فلترة»</strong> لعرض سجلات الطلاب.
    </v-alert>

    <!-- ── Data Table (الجدول الرئيسي - الحقول الأساسية والمهمة) ── -->
    <custom-data-table
      ref="table"
      v-bind="{
        items: displayedItems,
        getData,
        headers,
        delItem: url,
        editItem,
        create: createStudent,
      }"
      :hasFilter="false"
      :log="false"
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
            {{ item.is_active ? 'مفعل' : 'غير مفعل' }}
          </v-chip>
        </template>

        <!-- 15. العمليات والإجراءات (زر العين لإظهار الحقول المخفية + التعديل + الحذف) -->
        
      </template>
    </custom-data-table>

    <!-- ── ديالوج الملف الشامل للطالب (زر العين - الحقول المخفية) ── -->
    <student-details-dialog
      v-model="detailsDialog"
      :student="selectedStudent"
      :get-image-url="getImageUrl"
      :format-date="formatDate"
      @edit="editItem"
    />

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
import StudentDetailsDialog from './StudentDetailsDialog.vue';

export default {
  name: 'StudentsView',
  components: {
    AddStudents,
    QuickEditStudentDialog,
    StudentDetailsDialog,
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
      hasAppliedFilter: false,
      governorateOptions: [{ id: 'all', name_ar: 'الكل', text: 'الكل', value: 'all' }],
      institutionTypeOptions: [
        { text: 'مدارس التعليم العام', value: 'school' },
        { text: 'الجامعات والكليات', value: 'university' },
        { text: 'المعاهد ومراكز التدريب', value: 'institute' },
      ],
      filterInstitutionType: 'school',
      lastInstitutionType: 'school',
      filterGovernorate: null,
      filterDirectorate: null,
      filterOrganization: null,
      filterGender: null,
      filterActive: null,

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
        { text: "غير مفعل فقط", value: false },
      ],
    };
  },
  computed: {
    displayedItems() {
      return this.hasAppliedFilter ? this.items : { count: 0, results: [], pagination: {} };
    },
    isRealGovernorate() {
      return Boolean(this.filterGovernorate && this.filterGovernorate !== 'all');
    },
    isSchoolFilter() {
      return this.filterInstitutionType === 'school';
    },
    isOrgDisabled() {
      if (this.isSchoolFilter) {
        return !this.isRealGovernorate || !this.filterDirectorate;
      }
      return !this.isRealGovernorate;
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
        governorate: this.isRealGovernorate ? this.filterGovernorate : undefined,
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
  mounted() {
    this.loadGovernorateOptions();
  },
  methods: {
    async loadGovernorateOptions() {
      try {
        const res = await this.$axios.get('api/common/governorate/all/', {
          params: { paginate: true, hasPagination: true, page: 1, page_size: 100 },
        });
        const list = Array.isArray(res?.data) ? res.data : (res?.data?.results || res?.data?.data || []);
        this.governorateOptions = [
          { id: 'all', name_ar: 'الكل', text: 'الكل', value: 'all' },
          ...list.map(g => ({
            ...g,
            text: g.name_ar || g.name_en || g.name || String(g.id),
            value: g.id,
          })),
        ];
      } catch (err) {
        console.error('Failed to load governorates:', err);
      }
    },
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
      if (!this.hasAppliedFilter || !this.filterGovernorate) {
        this.items = { count: 0, results: [], pagination: {} };
        return this.items;
      }
      this.loading = true;
      const queryParams = {
        ...(params?.params || params || {}),
      };

      queryParams.institution_type = this.filterInstitutionType || 'school';
      if (this.isRealGovernorate) queryParams.governorate = this.filterGovernorate;
      if (this.filterDirectorate) queryParams.directorate = this.filterDirectorate;
      if (this.filterOrganization) queryParams.organization = this.filterOrganization;
      if (this.filterGender) queryParams.gender = this.filterGender;
      if (this.filterActive !== null && this.filterActive !== undefined) queryParams.is_active = this.filterActive;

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
      if (this.lastInstitutionType === next) return;
      this.lastInstitutionType = next;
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
      this.$refs.filterForm?.resetValidation?.();
      if (!this.hasAppliedFilter) return;
      if (this.$refs.table) {
        this.$refs.table.params.page = 1;
        this.$refs.table.fetchData();
      } else {
        this.getData();
      }
    },

    onGovernorateChange(val) {
      this.filterGovernorate = val;
      this.filterDirectorate = null;
      this.filterOrganization = null;
      this.$refs.filterForm?.resetValidation?.();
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

    async applyFilters() {
      if (this.$refs.filterForm?.validate) {
        const { valid } = await this.$refs.filterForm.validate();
        if (!valid) return;
      }
      if (!this.filterGovernorate) return;
      this.hasAppliedFilter = true;
      await this.$nextTick();
      if (this.$refs.table) {
        this.$refs.table.params.page = 1;
        this.$refs.table.fetchData();
      } else {
        await this.getData();
      }
    },

    resetFilters() {
      if (!this.filterInstitutionType) {
        this.filterInstitutionType = 'school';
      }
      this.lastInstitutionType = this.filterInstitutionType;
      this.filterGovernorate = null;
      this.filterDirectorate = null;
      this.filterOrganization = null;
      this.filterGender = null;
      this.filterActive = null;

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
      this.hasAppliedFilter = false;
      this.items = { count: 0, results: [], pagination: {} };

      if (this.$refs.table) {
        this.$refs.table.params.search = "";
        this.$refs.table.params.page = 1;
      }
      this.$refs.filterForm?.resetValidation?.();
    },

    createStudent() {
      this.data = { is_active: true, gender: 1 };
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
      if (type === 'university') return 'mdi-town-hall';
      if (type === 'institute') return 'mdi-certificate-outline';
      return 'mdi-school-outline';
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