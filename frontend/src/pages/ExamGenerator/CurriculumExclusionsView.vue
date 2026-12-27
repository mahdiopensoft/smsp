<template>
  <div class="qb-curriculum-exclusions-v4">
    <!-- ══════════════════════════════════════════════════════════════════════════ -->
    <!-- 1. FILTER FIELDS BAR (OPTIONS & SEARCH) -->
    <!-- ══════════════════════════════════════════════════════════════════════════ -->
    <filter-fields label="خيارات التصفية والبحث في سجل المحذوفات" class="main-card border-0 pa-5 rounded-2xl mb-6 elevation-1">
      <v-row dense class="align-center">
        <!-- 1. نوع المؤسسة التعليمية -->
        <auto-list
          v-model="filterListInstType"
          name="LocalTextOption"
          :objects="institutionTypeOptions"
          cols="3"
          label="نوع المؤسسة التعليمية"
          icon="domain"
          :add="false"
        />

        <!-- 2. العام الدراسي -->
        <auto-list
          v-model="filterListYear"
          name="AcademicYear"
          placeholder="العام الدراسي"
          label="العام الدراسي"
          cols="3"
          :add="false"
        />

        <!-- 3. نطاق الحذف (وحدة / درس) -->
        <auto-list
          v-model="filterExclusionType"
          name="LocalOption"
          :objects="[
            { value: null, title: 'كافة النطاقات (وحدات ودروس)' },
            { value: 'unit', title: 'وحدات دراسية كاملة' },
            { value: 'lesson', title: 'دروس وموضوعات محددة' }
          ]"
          cols="3"
          label="نطاق الحذف"
          icon="shape-outline"
          :add="false"
        />

        <!-- 4. أزرار الإجراءات -->
        <v-col cols="auto" class="d-flex align-center gap-2 mb-6">
          <custom-btn
            type="filter"
            label="فلترة"
            color="primary"
            class="font-weight-bold px-6"
            :click="applyFilters"
          />
          <custom-btn
            icon="filter-off"
            :click="resetFilters"
            variant="tonal"
            color="error"
            label="الغاء فلترة"
            class="font-weight-bold"
          />
        </v-col>
      </v-row>
    </filter-fields>

    <!-- ══════════════════════════════════════════════════════════════════════════ -->
    <!-- 3. ACTIVE APPROVED EXCLUSIONS DATA TABLE -->
    <!-- ══════════════════════════════════════════════════════════════════════════ -->
    <custom-data-table
      ref="tableRef"
      v-bind="{
        items,
        getData,
        headers: exclusionsTableHeaders,
        delItem: url,
        create: openExclusionDialog,
      }"
      :hasFilter="false"
      :log="false"
      :customLoading="loadingList"
    
      :actionList="(item) => ([
        { label: 'تعديل', onClick: () => openEditExclusionDialog(item) },
        item.is_active
          ? { label: 'إلغاء الحذف وتضمين الكل', onClick: () => toggleGroupExclusionActive(item, false) }
          : { label: 'إعادة تفعيل استبعاد الكل', onClick: () => toggleGroupExclusionActive(item, true) },
      ]).map((a) => ({ title_ar: a.label, title_en: a.label, click: a.onClick }))">
      <template v-slot:item-slot="{ item, key }">
        <!-- 1. العام الدراسي -->
        <template v-if="key === 'academic_year_name'">
          <span class="font-weight-medium text-body-2">{{ item.academic_year_name || '-' }}</span>
        </template>

        <!-- 2. نوع المؤسسة التعليمية -->
        <template v-else-if="key === 'institution_type'">
          <span class="text-body-2 font-weight-medium">
            {{ item.institution_type === 'university' ? 'جامعي' : item.institution_type === 'institute' ? 'معهد مهني' : 'مدرسي' }}
          </span>
        </template>

        <!-- 3. المادة أو المقرر الدراسي -->
        <template v-else-if="key === 'subject_display'">
          <span class="font-weight-bold text-body-2">{{ getSubjectDisplay(item) }}</span>
        </template>

        <!-- 4. التصنيف الأكاديمي والهرمي (الصف / المسار / التخصص) -->
        <template v-else-if="key === 'hierarchy_display'">
          <span class="text-caption font-weight-medium text-medium-emphasis">
            {{ getHierarchyDisplay(item) }}
          </span>
        </template>

        <!-- 5. نطاق الحذف -->
        <template v-else-if="key === 'exclusion_type'">
          <span class="text-body-2 font-weight-medium">
            {{ item.exclusion_type_display || '-' }}
          </span>
        </template>

        <!-- 6. المحتوى المستبعد بدقة (مجمّع للمادة) -->
        <template v-else-if="key === 'target_name'">
          <div :title="getGroupedTargetsTitle(item)">
            <div v-if="item.unit_names?.length" class="font-weight-bold text-body-2" :class="item.is_active ? 'text-error' : 'text-medium-emphasis'">
              {{ item.unit_names.slice(0, 2).join('، ') }}<span v-if="item.unit_names.length > 2"> (+{{ item.unit_names.length - 2 }} أخرى)</span>
            </div>
            <div v-if="item.lesson_names?.length" class="text-caption text-medium-emphasis">
              دروس: {{ item.lesson_names.slice(0, 2).join('، ') }}<span v-if="item.lesson_names.length > 2"> (+{{ item.lesson_names.length - 2 }})</span>
            </div>
          </div>
        </template>

        <!-- 7. رقم أو قرار ومبرر الاستبعاد -->
        <template v-else-if="key === 'reason'">
          <div v-if="item.reason" class="text-caption text-truncate" style="max-width: 260px;" :title="item.reason">
            {{ item.reason }}
          </div>
          <span v-else class="text-caption text-medium-emphasis">-</span>
        </template>

        <!-- 8. حالة التفعيل -->
        <template v-else-if="key === 'is_active'">
          <v-chip
            size="x-small"
            :color="item.is_active ? 'success' : 'error'"
            variant="tonal"
            class="font-weight-medium"
          >
            {{ item.is_active ? 'مفعل' : 'غير مفعل' }}
          </v-chip>
        </template>
      </template>
    </custom-data-table>

    <!-- ══════════════════════════════════════════════════════════════════════════ -->
    <!-- 4. CUSTOM DIALOG: DEFINE & MANAGE CURRICULUM EXCLUSIONS -->
    <!-- ══════════════════════════════════════════════════════════════════════════ -->
    <custom-dialog
      v-model="exclusionDialog"
      :title="isEditMode ? 'تعديل المحذوفات من المنهج والمقررات' : 'تحديد واستبعاد موضوعات من المنهج والمقررات'"
      width="1150px"
      height="auto"
      persistent
    >
      <v-form ref="exclusionFormRef" :key="dialogOpenSeq" @submit.prevent>
      <div class="pa-4 pa-md-5">
        <!-- ── Section 1: Unified Equal-Sized Hierarchy Filter Fields (No Dividers) ── -->
        <v-card class="main-card pa-4 rounded-xl border-subtle mb-4" elevation="0">
          <v-row dense class="align-start">
            <auto-list
              v-model="institutionType"
              name="LocalTextOption"
              :objects="institutionTypeOptions"
              cols="4"
              label="نوع المؤسسة التعليمية"
              icon="domain"
              :add="false"
              :rules="[$required]"
              @update:model-value="onInstitutionTypeChange"
            />
            <auto-list
              v-model="selectedYearId"
              name="AcademicYear"
              placeholder="العام الدراسي المستهدف"
              label="العام الدراسي"
              cols="4"
              :add="false"
              :rules="[$required]"
              @update:model-value="onYearOrSubjectChange"
            />

            <!-- 🏫 SCHOOL SELECTORS -->
            <template v-if="institutionType === 'school'">
              <auto-list
                v-model="selectedStageId"
                name="EducationalStage"
                placeholder="المرحلة الدراسية"
                label="المرحلة الدراسية"
                cols="4"
                :add="false"
                :rules="[$required]"
                @update:model-value="onStageChange"
              />
              <auto-list
                v-model="selectedClassTrackId"
                name="ClassTrackByStage"
                :param="selectedStageId"
                placeholder="الصف والمسار الدراسي"
                label="الصف والمسار"
                cols="4"
                :add="false"
                :rules="[$required]"
                :disabled="!selectedStageId"
                @update:model-value="onClassTrackChange"
              />
              <auto-list
                v-model="selectedSubjectId"
                name="Subject"
                :param="selectedClassTrackId"
                placeholder="المادة الدراسية"
                label="المادة الدراسية"
                cols="4"
                :add="false"
                :rules="[$required]"
                :disabled="!selectedClassTrackId"
                @update:model-value="onYearOrSubjectChange"
              />
            </template>

            <!-- 🎓 UNIVERSITY SELECTORS -->
            <template v-if="institutionType === 'university'">
              <auto-list
                v-model="selectedCollegeId"
                name="College"
                placeholder="الكلية الجامعية"
                label="الكلية"
                cols="4"
                :add="false"
                :rules="[$required]"
                @update:model-value="onCollegeChange"
              />
              <auto-list
                v-model="selectedDepartmentId"
                name="DepartmentByCollege"
                :param="selectedCollegeId"
                placeholder="القسم الأكاديمي"
                label="القسم"
                cols="4"
                :add="false"
                :rules="[$required]"
                :disabled="!selectedCollegeId"
                @update:model-value="onDepartmentChange"
              />
              <auto-list
                v-model="selectedSpecializationId"
                name="Specialization"
                :param="selectedDepartmentId || selectedCollegeId"
                placeholder="التخصص الأكاديمي"
                label="التخصص"
                cols="4"
                :add="false"
                :rules="[$required]"
                :disabled="!selectedCollegeId && !selectedDepartmentId"
                @update:model-value="onSpecializationChange"
              />
              <auto-list
                v-model="selectedSemesterSubjectId"
                name="SemesterSubject"
                :param="selectedSpecializationId"
                placeholder="مقرر الفصل الجامعي"
                label="المقرر الجامعي"
                cols="4"
                :add="false"
                :rules="[$required]"
                :disabled="!selectedSpecializationId"
                @update:model-value="onYearOrSubjectChange"
              />
            </template>

            <!-- 🏢 INSTITUTE SELECTORS -->
            <template v-if="institutionType === 'institute'">
              <auto-list
                v-model="selectedInstituteFieldId"
                name="InstituteField"
                placeholder="المجال المهني"
                label="المجال"
                cols="4"
                :add="false"
                :rules="[$required]"
                @update:model-value="onInstituteFieldChange"
              />
              <auto-list
                v-model="selectedInstituteEducationSystemId"
                name="InstituteEducationSystem"
                :param="selectedInstituteFieldId"
                placeholder="نظام التعليم"
                label="نظام التدريب"
                cols="4"
                :add="false"
                :rules="[$required]"
                :disabled="!selectedInstituteFieldId"
                @update:model-value="onInstituteEduSystemChange"
              />
              <auto-list
                v-model="selectedInstituteSpecializationId"
                name="InstituteSpecialization"
                :param="selectedInstituteSpecParam"
                placeholder="التخصص المهني"
                label="التخصص"
                cols="4"
                :add="false"
                :rules="[$required]"
                :disabled="!selectedInstituteEducationSystemId"
                @update:model-value="onInstituteSpecChange"
              />
              <auto-list
                v-model="selectedInstituteCurriculumId"
                name="InstituteCurriculum"
                :param="selectedInstituteSpecializationId"
                placeholder="الخطة التدريبية"
                label="الخطة"
                cols="4"
                :add="false"
                :rules="[$required]"
                :disabled="!selectedInstituteSpecializationId"
                @update:model-value="onInstituteCurriculumChange"
              />
              <auto-list
                v-model="selectedInstituteSubjectId"
                name="InstituteSubject"
                :param="selectedInstituteCurriculumId"
                placeholder="المادة التدريبية"
                label="المادة التدريبية"
                cols="4"
                :add="false"
                :rules="[$required]"
                :disabled="!selectedInstituteCurriculumId"
                @update:model-value="onYearOrSubjectChange"
              />
            </template>

            <custom-text-field
              v-model="decreeReason"
              label="رقم القرار / التعميم أو مبرر الحذف"
              icon="file-document-edit-outline"
              placeholder="مثال: تعميم وزاري رقم (14) باستبعاد الموضوعات الإثرائية"
              :cols="institutionType === 'school' ? '4' : (institutionType === 'institute' ? '8' : '12')"
            />
          </v-row>
        </v-card>

        <!-- ── Section 2: Interactive Curriculum Units & Lessons Tree ── -->
        <!-- A. Loading State -->
        <div v-if="loadingTree" class="text-center py-10 rounded-xl border-subtle bg-card">
          <v-progress-circular indeterminate color="primary" size="44" class="mb-3" />
          <p class="text-subtitle-2 font-weight-bold text-slate-700 mb-0">جاري تحميل شجرة موضوعات ووحدات المنهج...</p>
        </div>

        <!-- B. No Subject Selected State -->
        <div v-else-if="!isSubjectSelected" class="text-center py-10 rounded-xl border-subtle bg-slate-50">
          <v-avatar size="52" color="primary" variant="tonal" class="mb-3">
            <v-icon size="28" color="primary">mdi-cursor-default-click-outline</v-icon>
          </v-avatar>
          <h4 class="text-subtitle-1 font-weight-bold text-slate-800 mb-1">يرجى تحديد المادة أو المقرر الدراسي</h4>
          <p class="text-caption text-medium-emphasis mb-0">
            حدد العام الدراسي والمادة أعلاه لعرض قائمة الوحدات والدروس وتحديد المستبعد منها.
          </p>
        </div>

        <!-- C. Empty Units in Syllabus State -->
        <div v-else-if="treeData.length === 0" class="text-center py-10 rounded-xl border-subtle bg-slate-50">
          <v-avatar size="52" color="warning" variant="tonal" class="mb-3">
            <v-icon size="28" color="warning">mdi-folder-alert-outline</v-icon>
          </v-avatar>
          <h4 class="text-subtitle-1 font-weight-bold text-slate-800 mb-1">لا توجد وحدات أو دروس مسجلة لهذه المادة</h4>
          <p class="text-caption text-medium-emphasis mb-0">
            يرجى التأكد من تهيئة وإدخال وحدات ودروس المادة في شاشات النظام الأكاديمي أولاً.
          </p>
        </div>

        <!-- D. Active Curriculum Tree Panel -->
        <div v-else>
          <v-alert
            v-if="hadExistingExclusions && !isEditMode"
            type="warning"
            variant="tonal"
            density="compact"
            rounded="lg"
            class="mb-3 text-body-2 font-weight-medium"
          >
            هذه المادة لديها محذوفات مسجّلة مسبقاً لهذا العام الدراسي — أي تعديل وحفظ الآن سيُحدّث السجل الحالي ولن يُضيف سجلاً جديداً.
          </v-alert>

          <!-- Unified Calm Summary Strip & Official Bulk Actions -->
          <div class="tree-summary-bar d-flex align-center justify-space-between flex-wrap gap-3 mb-4 px-4 py-2 rounded-xl border-subtle">
            <div class="ce-metrics-strip d-flex align-center flex-wrap">
              <div class="ce-metric-item">
                <v-icon size="16" color="primary">mdi-book-multiple-outline</v-icon>
                <span class="ce-metric-num">{{ treeData.length }}</span>
                <span class="ce-metric-lbl">وحدات دراسية</span>
              </div>
              <div class="ce-metric-item">
                <v-icon size="16" :color="excludedUnitsCount > 0 ? 'error' : 'medium-emphasis'">mdi-folder-remove-outline</v-icon>
                <span class="ce-metric-num" :class="{ 'text-error': excludedUnitsCount > 0 }">{{ excludedUnitsCount }}</span>
                <span class="ce-metric-lbl">وحدات مستبعدة</span>
              </div>
              <div class="ce-metric-item">
                <v-icon size="16" color="primary">mdi-format-list-bulleted</v-icon>
                <span class="ce-metric-num">{{ totalLessonsCount }}</span>
                <span class="ce-metric-lbl">دروس وموضوعات</span>
              </div>
              <div class="ce-metric-item">
                <v-icon size="16" :color="excludedLessonsCount > 0 ? 'error' : 'medium-emphasis'">mdi-book-cancel-outline</v-icon>
                <span class="ce-metric-num" :class="{ 'text-error': excludedLessonsCount > 0 }">{{ excludedLessonsCount }}</span>
                <span class="ce-metric-lbl">دروس مستبعدة</span>
              </div>
            </div>

            <div class="d-flex align-center gap-2">
              <custom-btn
                label="استبعاد الكل"
                icon="folder-remove-outline"
                color="error"
                variant="outlined"
                :click="excludeAll"
              />
              <custom-btn
                label="تضمين الكل"
                icon="check-all"
                color="primary"
                variant="outlined"
                :click="includeAll"
              />
            </div>
          </div>

          <!-- Units Cards List (Collapsible, collapsed by default, scrollable without clipping) -->
          <div class="units-scroll-list d-flex flex-column gap-3 pe-1">
            <div
              v-for="unit in treeData"
              :key="unit.id"
              class="unit-card rounded-xl border-subtle transition-all"
              :class="{ 'unit-card--excluded': unit.is_excluded }"
            >
              <!-- Collapsible Unit Header -->
              <div
                class="unit-card__header pa-3 px-4 d-flex align-center justify-space-between flex-wrap gap-2 cursor-pointer"
                :class="{ 'border-b-subtle': isUnitExpanded(unit.id) }"
                @click="toggleUnitExpand(unit.id)"
              >
                <div class="d-flex align-center gap-3">
                  <v-icon size="20" color="medium-emphasis" class="unit-chevron" :class="{ 'is-open': isUnitExpanded(unit.id) }">
                    mdi-chevron-down
                  </v-icon>
                  <v-avatar
                    size="34"
                    rounded="lg"
                    :color="unit.is_excluded ? 'error' : 'primary'"
                    variant="tonal"
                    class="font-weight-bold text-body-2"
                  >
                    {{ unit.order || '#' }}
                  </v-avatar>
                  <div>
                    <div class="d-flex align-center gap-2 flex-wrap">
                      <h4 class="text-subtitle-2 font-weight-bold mb-0 text-high-emphasis">
                        {{ unit.name }}
                      </h4>
                      <v-chip
                        v-if="unit.is_excluded"
                        size="x-small"
                        color="error"
                        variant="tonal"
                        class="font-weight-medium"
                      >
                        مستبعدة بالكامل
                      </v-chip>
                      <v-chip
                        v-else-if="getUnitExcludedLessonsCount(unit) > 0"
                        size="x-small"
                        color="error"
                        variant="tonal"
                        class="font-weight-medium"
                      >
                        {{ getUnitExcludedLessonsCount(unit) }} دروس مستبعدة
                      </v-chip>
                    </div>
                    <span class="text-caption text-medium-emphasis">
                      تتضمن {{ unit.lessons ? unit.lessons.length : 0 }} دروس وموضوعات
                    </span>
                  </div>
                </div>

                <!-- Unit Exclusion Switch -->
                <div class="d-flex align-center gap-2" @click.stop>
                  <span class="text-caption font-weight-medium text-medium-emphasis">
                    {{ unit.is_excluded ? 'الوحدة مستبعدة بالكامل' : 'استبعاد كامل الوحدة' }}
                  </span>
                  <v-switch
                    v-model="unit.is_excluded"
                    color="error"
                    density="compact"
                    hide-details
                    inset
                    @update:model-value="(val) => onUnitToggle(unit, val)"
                  />
                </div>
              </div>

              <!-- Collapsible Unit Lessons Grid -->
              <v-expand-transition>
                <div v-show="isUnitExpanded(unit.id)" class="pa-3">
                <div
                  v-if="!unit.lessons || unit.lessons.length === 0"
                  class="text-center py-2 text-medium-emphasis text-caption"
                >
                  لا توجد دروس مدخلة تحت هذه الوحدة.
                </div>
                <v-row dense v-else>
                  <v-col
                    v-for="lesson in unit.lessons"
                    :key="lesson.id"
                    cols="12"
                    sm="6"
                  >
                    <div
                      class="lesson-item pa-2 px-3 rounded-lg border-subtle d-flex align-center justify-space-between gap-2 transition-all cursor-pointer"
                      :class="{
                        'lesson-item--excluded': lesson.is_excluded || unit.is_excluded,
                        'lesson-item--included': !lesson.is_excluded && !unit.is_excluded
                      }"
                      @click="!unit.is_excluded && (lesson.is_excluded = !lesson.is_excluded)"
                    >
                      <div class="d-flex align-center gap-2 overflow-hidden">
                        <v-icon
                          size="17"
                          :color="lesson.is_excluded || unit.is_excluded ? 'error' : 'medium-emphasis'"
                        >
                          {{ lesson.is_excluded || unit.is_excluded ? 'mdi-close-circle-outline' : 'mdi-book-outline' }}
                        </v-icon>
                        <span
                          class="text-body-2 font-weight-medium text-truncate"
                          :class="lesson.is_excluded || unit.is_excluded ? 'text-medium-emphasis text-decoration-line-through' : 'text-high-emphasis'"
                        >
                          {{ lesson.name }}
                        </span>
                      </div>

                      <div class="d-flex align-center gap-2 flex-shrink-0" @click.stop>
                        <v-chip
                          size="x-small"
                          :color="lesson.is_excluded || unit.is_excluded ? 'error' : 'secondary'"
                          variant="tonal"
                          class="font-weight-medium"
                        >
                          {{ lesson.is_excluded || unit.is_excluded ? 'مستبعد' : 'مشمول' }}
                        </v-chip>

                        <v-checkbox-btn
                          v-model="lesson.is_excluded"
                          :disabled="unit.is_excluded"
                          color="error"
                          density="compact"
                          hide-details
                        />
                      </div>
                    </div>
                  </v-col>
                </v-row>
                </div>
              </v-expand-transition>
            </div>
          </div>
        </div>
      </div>
      </v-form>

      <!-- Dialog Action Buttons -->
      <template #actions>
        <div class="w-100 d-flex align-center justify-space-between flex-wrap gap-3">
          <div class="d-flex align-center gap-2">
            <v-icon color="primary" size="20">mdi-shield-check-outline</v-icon>
            <span class="text-caption font-weight-bold text-medium-emphasis">
              عند الحفظ، سيتم اعتماد المحذوفات رسمياً واستبعادها من نماذج الاختبارات لذلك العام.
            </span>
          </div>

          <div class="d-flex align-center gap-2">
            <custom-btn type="cancel" :click="() => { exclusionDialog = false; }" elevation="0" />
            <custom-btn
              :type="isUpdatingExisting ? 'update' : 'save'"
              :color="isUpdatingExisting ? 'warning' : 'primary'"
              :label="isUpdatingExisting ? 'تعديل المحذوفات' : 'حفظ واعتماد المحذوفات لهذا العام'"
              class="px-6 font-weight-bold shadow-sm"
              :loading="saving"
              :disabled="loadingTree || saving"
              :click="saveExclusions"
            />
          </div>
        </div>
      </template>
    </custom-dialog>
  </div>
</template>

<script setup>
import { ref, computed, nextTick, getCurrentInstance } from 'vue'
import { examsService } from '@/services/examsService'

const { proxy } = getCurrentInstance()

// Endpoint URL for custom-data-table
const url = "api/exams/curriculum-exclusions/"

// Table State
const tableRef = ref(null)
const items = ref({ count: 0, results: [] })
const loadingList = ref(false)

// Table Filter State
const institutionTypeOptions = [
  { text: 'مدارس التعليم العام', value: 'school', icon: 'mdi-school' },
  { text: 'الجامعات والكليات', value: 'university', icon: 'mdi-domain' },
  { text: 'المعاهد ومراكز التدريب', value: 'institute', icon: 'mdi-tools' },
]
const filterListInstType = ref(null)
const filterListYear = ref(null)
const filterExclusionType = ref(null)
const searchExclusionsQuery = ref('')

// Dialog & Creation State
const exclusionDialog = ref(false)
const institutionType = ref('school')
const selectedYearId = ref(null)

// School Hierarchy Selectors
const selectedStageId = ref(null)
const selectedClassTrackId = ref(null)
const selectedSubjectId = ref(null)

// University Hierarchy Selectors
const selectedCollegeId = ref(null)
const selectedDepartmentId = ref(null)
const selectedSpecializationId = ref(null)
const selectedSemesterSubjectId = ref(null)

// Institute Hierarchy Selectors
const selectedInstituteFieldId = ref(null)
const selectedInstituteEducationSystemId = ref(null)
const selectedInstituteSpecializationId = ref(null)
const selectedInstituteCurriculumId = ref(null)
const selectedInstituteSubjectId = ref(null)

// Decree / Reason
const decreeReason = ref('')

// Curriculum Tree State inside Dialog
const loadingTree = ref(false)
const saving = ref(false)
const treeData = ref([])

// Table Headers Definition
const exclusionsTableHeaders = [
  { title: 'العام الدراسي', key: 'academic_year_name', sortable: true, width: '130px' },
  { title: 'المؤسسة', key: 'institution_type', sortable: true, width: '85px' },
  { title: 'المادة / المقرر', key: 'subject_display', sortable: true, minWidth: '130px' },
  { title: 'المرحلة / الصف', key: 'hierarchy_display', sortable: false, minWidth: '140px' },
  { title: 'النطاق', key: 'exclusion_type', sortable: true, width: '90px' },
  { title: 'المحتوى المستبعد', key: 'target_name', sortable: true, minWidth: '180px' },
  { title: 'مبرر الحذف', key: 'reason', sortable: false, minWidth: '140px' },
  { title: 'الحالة', key: 'is_active', align: 'center', sortable: true, width: '80px' },
]



// Dialog Computed Props
const selectedInstituteSpecParam = computed(() => {
  const p = {}
  if (selectedInstituteFieldId.value) p.field = selectedInstituteFieldId.value
  if (selectedInstituteEducationSystemId.value) p.education_system = selectedInstituteEducationSystemId.value
  return Object.keys(p).length ? p : null
})

const isSubjectSelected = computed(() => {
  if (institutionType.value === 'school') return Boolean(selectedSubjectId.value)
  if (institutionType.value === 'university') return Boolean(selectedSemesterSubjectId.value)
  if (institutionType.value === 'institute') return Boolean(selectedInstituteSubjectId.value)
  return false
})

const excludedUnitsCount = computed(() => {
  return treeData.value.filter(u => u.is_excluded).length
})

const totalLessonsCount = computed(() => {
  return treeData.value.reduce((acc, u) => acc + (u.lessons?.length || 0), 0)
})

const excludedLessonsCount = computed(() => {
  let count = 0
  for (const u of treeData.value) {
    if (u.is_excluded) {
      count += u.lessons?.length || 0
    } else {
      count += u.lessons?.filter(l => l.is_excluded).length || 0
    }
  }
  return count
})

// ══════════════════════════════════════════════════════════════════════════════
// Lifecycle & Table Methods
// ══════════════════════════════════════════════════════════════════════════════
// Note: custom-data-table automatically triggers initial getData() on mount.

async function getData(params = {}) {
  loadingList.value = true
  const queryParams = {
    ...(params?.params || params || {}),
  }

  if (filterListInstType.value && filterListInstType.value !== 'all') {
    queryParams.institution_type = filterListInstType.value
  }
  if (filterListYear.value) {
    queryParams.academic_year = filterListYear.value
  }
  if (filterExclusionType.value) {
    queryParams.exclusion_type = filterExclusionType.value
  }
  if (searchExclusionsQuery.value && searchExclusionsQuery.value.trim()) {
    queryParams.search = searchExclusionsQuery.value.trim()
  }

  try {
    const res = await examsService.getGroupedCurriculumExclusions(queryParams)
    if (res && res.results) {
      items.value = res
    } else if (Array.isArray(res)) {
      items.value = { count: res.length, results: res }
    } else {
      items.value = { count: 0, results: [] }
    }
    return items.value
  } catch (err) {
    console.error('فشل جلب سجل المحذوفات:', err)
    items.value = { count: 0, results: [] }
  } finally {
    loadingList.value = false
  }
}

function applyFilters() {
  getData()
}

function resetFilters() {
  filterListInstType.value = null
  filterListYear.value = null
  filterExclusionType.value = null
  searchExclusionsQuery.value = ''
  getData()
}

function getSubjectDisplay(item) {
  return item.subject_name || item.semester_subject_name || item.institute_subject_name || '-'
}

function getHierarchyDisplay(item) {
  if (item.institution_type === 'school') {
    return [item.stage_name, item.class_track_name].filter(Boolean).join(' - ') || '-'
  }
  if (item.institution_type === 'university') {
    return [item.college_name, item.department_name, item.specialization_name].filter(Boolean).join(' - ') || '-'
  }
  if (item.institution_type === 'institute') {
    return [item.institute_field_name, item.institute_specialization_name].filter(Boolean).join(' - ') || '-'
  }
  return '-'
}

function getGroupedTargetsTitle(item) {
  return [...(item?.unit_names || []), ...(item?.lesson_names || [])].join(' | ')
}

async function toggleGroupExclusionActive(item, nextActive) {
  try {
    const ids = item?.exclusion_ids?.length ? item.exclusion_ids : [item.id]
    await examsService.toggleCurriculumExclusionGroupActive(ids, nextActive)
    item.is_active = nextActive
    proxy?.$snack?.('update')
    await getData()
    if (exclusionDialog.value && isSubjectSelected.value) {
      await onYearOrSubjectChange()
    }
  } catch (err) {
    console.error('فشل تحديث حالة استبعاد المادة:', err)
    proxy?.$alert?.('errorData', { message: err?.response?.data?.message || 'فشل تحديث حالة الاستبعاد' })
  }
}

// ══════════════════════════════════════════════════════════════════════════════
// Dialog Management & Hierarchy Handlers
// ══════════════════════════════════════════════════════════════════════════
const exclusionFormRef = ref(null)
const dialogOpenSeq = ref(0)
const isEditMode = ref(false)

function resetExclusionDialogState() {
  isEditMode.value = false
  institutionType.value = 'school'
  selectedYearId.value = null
  decreeReason.value = ''
  expandedUnits.value = {}
  hadExistingExclusions.value = false
  onInstitutionTypeChange()
}

function openExclusionDialog() {
  resetExclusionDialogState()
  dialogOpenSeq.value += 1
  exclusionDialog.value = true
  nextTick(() => {
    exclusionFormRef.value?.resetValidation?.()
  })
}

async function openEditExclusionDialog(item) {
  resetExclusionDialogState()
  isEditMode.value = true
  institutionType.value = item.institution_type || 'school'
  selectedYearId.value = item.academic_year || null
  decreeReason.value = item.reason || ''
  if (institutionType.value === 'school') {
    selectedStageId.value = item.stage ?? null
    selectedClassTrackId.value = item.class_track ?? null
    selectedSubjectId.value = item.school_subject ?? item.subject ?? null
  } else if (institutionType.value === 'university') {
    selectedCollegeId.value = item.college ?? null
    selectedDepartmentId.value = item.department ?? null
    selectedSpecializationId.value = item.specialization ?? null
    selectedSemesterSubjectId.value = item.semester_subject ?? null
  } else if (institutionType.value === 'institute') {
    selectedInstituteFieldId.value = item.institute_field ?? null
    selectedInstituteEducationSystemId.value = item.institute_education_system ?? null
    selectedInstituteSpecializationId.value = item.institute_specialization ?? null
    selectedInstituteCurriculumId.value = item.institute_curriculum ?? null
    selectedInstituteSubjectId.value = item.institute_subject ?? null
  }
  dialogOpenSeq.value += 1
  exclusionDialog.value = true
  await nextTick()
  exclusionFormRef.value?.resetValidation?.()
  await onYearOrSubjectChange()
}

function onInstitutionTypeChange() {
  selectedStageId.value = null
  selectedClassTrackId.value = null
  selectedSubjectId.value = null
  selectedCollegeId.value = null
  selectedDepartmentId.value = null
  selectedSpecializationId.value = null
  selectedSemesterSubjectId.value = null
  selectedInstituteFieldId.value = null
  selectedInstituteEducationSystemId.value = null
  selectedInstituteSpecializationId.value = null
  selectedInstituteCurriculumId.value = null
  selectedInstituteSubjectId.value = null
  treeData.value = []
}

function onStageChange() { selectedClassTrackId.value = null; selectedSubjectId.value = null; treeData.value = [] }
function onClassTrackChange() { selectedSubjectId.value = null; treeData.value = [] }
function onCollegeChange() { selectedDepartmentId.value = null; selectedSpecializationId.value = null; selectedSemesterSubjectId.value = null; treeData.value = [] }
function onDepartmentChange() { selectedSpecializationId.value = null; selectedSemesterSubjectId.value = null; treeData.value = [] }
function onSpecializationChange() { selectedSemesterSubjectId.value = null; treeData.value = [] }
function onInstituteFieldChange() { selectedInstituteEducationSystemId.value = null; selectedInstituteSpecializationId.value = null; selectedInstituteCurriculumId.value = null; selectedInstituteSubjectId.value = null; treeData.value = [] }
function onInstituteEduSystemChange() { selectedInstituteSpecializationId.value = null; selectedInstituteCurriculumId.value = null; selectedInstituteSubjectId.value = null; treeData.value = [] }
function onInstituteSpecChange() { selectedInstituteCurriculumId.value = null; selectedInstituteSubjectId.value = null; treeData.value = [] }
function onInstituteCurriculumChange() { selectedInstituteSubjectId.value = null; treeData.value = [] }

const expandedUnits = ref({})
const hadExistingExclusions = ref(false)
const initialSelectionSignature = ref('')
const isUpdatingExisting = computed(() => isEditMode.value || hadExistingExclusions.value)

function computeSelectionSignature(tree, reasonText) {
  const uIds = []
  const lIds = []
  for (const u of tree || []) {
    if (u.is_excluded) uIds.push(u.id)
    else if (u.lessons) {
      for (const l of u.lessons) if (l.is_excluded) lIds.push(l.id)
    }
  }
  uIds.sort((a, b) => a - b)
  lIds.sort((a, b) => a - b)
  return `${uIds.join(',')}|${lIds.join(',')}|${String(reasonText || '').trim()}`
}

function isUnitExpanded(unitId) { return Boolean(expandedUnits.value[unitId]) }
function toggleUnitExpand(unitId) { expandedUnits.value = { ...expandedUnits.value, [unitId]: !expandedUnits.value[unitId] } }
function getUnitExcludedLessonsCount(unit) { return (unit?.lessons || []).filter(l => l.is_excluded).length }

async function onYearOrSubjectChange() {
  expandedUnits.value = {}
  hadExistingExclusions.value = false
  initialSelectionSignature.value = ''
  if (!isSubjectSelected.value) {
    treeData.value = []
    return
  }

  loadingTree.value = true
  try {
    const params = {
      year_id: selectedYearId.value,
      institution_type: institutionType.value,
      subject_id: selectedSubjectId.value,
      stage_id: selectedStageId.value,
      class_track_id: selectedClassTrackId.value,
      semester_subject_id: selectedSemesterSubjectId.value,
      institute_subject_id: selectedInstituteSubjectId.value,
    }

    const res = await examsService.getCurriculumTreeForSubject(params)
    if (res && res.success) {
      treeData.value = res.tree || []
      hadExistingExclusions.value = Boolean(res.has_existing_exclusions) || treeData.value.some(u => u.is_excluded || (u.lessons || []).some(l => l.is_excluded))
      const firstReason = res.tree.find(u => u.reason)?.reason || res.tree.flatMap(u => u.lessons || []).find(l => l.reason)?.reason
      if (firstReason && !decreeReason.value) {
        decreeReason.value = firstReason
      }
      initialSelectionSignature.value = computeSelectionSignature(treeData.value, decreeReason.value)
    } else {
      treeData.value = []
    }
  } catch (err) {
    console.error('فشل جلب وحدات المنهج:', err)
    treeData.value = []
  } finally {
    loadingTree.value = false
  }
}

function onUnitToggle(unit, val) {
  if (unit.lessons) unit.lessons.forEach(l => { l.is_excluded = val })
}

function excludeAll() {
  treeData.value.forEach(u => {
    u.is_excluded = true
    if (u.lessons) u.lessons.forEach(l => { l.is_excluded = true })
  })
}

function includeAll() {
  treeData.value.forEach(u => {
    u.is_excluded = false
    if (u.lessons) u.lessons.forEach(l => { l.is_excluded = false })
  })
}

async function saveExclusions() {
  const validation = await exclusionFormRef.value?.validate?.()
  if (validation && !validation.valid) return

  if (!selectedYearId.value) {
    if (proxy?.$alert) proxy.$alert('errorData', { message: 'يرجى تحديد العام الدراسي أولاً' })
    return
  }
  if (!isSubjectSelected.value || treeData.value.length === 0) {
    if (proxy?.$alert) proxy.$alert('errorData', { message: 'يرجى تحديد المادة أو المقرر الدراسي والتأكد من وجود وحدات ودروس قبل الحفظ.' })
    return
  }

  const excluded_unit_ids = []
  const excluded_lesson_ids = []
  const scope_unit_ids = treeData.value.map(u => u.id)

  for (const u of treeData.value) {
    if (u.is_excluded) {
      excluded_unit_ids.push(u.id)
    } else if (u.lessons) {
      for (const l of u.lessons) {
        if (l.is_excluded) excluded_lesson_ids.push(l.id)
      }
    }
  }

  if (excluded_unit_ids.length === 0 && excluded_lesson_ids.length === 0 && !hadExistingExclusions.value) {
    if (proxy?.$alert) {
      proxy.$alert('errorData', { message: 'يرجى تحديد وحدة واحدة أو درس واحد على الأقل للاستبعاد قبل الحفظ.' })
    }
    return
  }

  if (isUpdatingExisting.value && computeSelectionSignature(treeData.value, decreeReason.value) === initialSelectionSignature.value) {
    proxy?.$snack?.('dublicateData', { message: 'هذه المحذوفات مسجّلة مسبقاً بنفس البيانات دون أي تعديل.' })
    return
  }

  saving.value = true
  try {
    const payload = {
      academic_year_id: selectedYearId.value,
      institution_type: institutionType.value,
      scope_unit_ids,
      excluded_unit_ids,
      excluded_lesson_ids,
      reason: decreeReason.value,
      stage_id: selectedStageId.value,
      class_track_id: selectedClassTrackId.value,
      subject_id: selectedSubjectId.value,
      college_id: selectedCollegeId.value,
      department_id: selectedDepartmentId.value,
      specialization_id: selectedSpecializationId.value,
      semester_subject_id: selectedSemesterSubjectId.value,
      institute_field_id: selectedInstituteFieldId.value,
      institute_education_system_id: selectedInstituteEducationSystemId.value,
      institute_specialization_id: selectedInstituteSpecializationId.value,
      institute_curriculum_id: selectedInstituteCurriculumId.value,
      institute_subject_id: selectedInstituteSubjectId.value,
    }

    const res = await examsService.syncCurriculumExclusions(payload)
    if (res && res.success) {
      const isUpdateOp = res.operation === 'update' || isUpdatingExisting.value
      proxy?.$snack?.(isUpdateOp ? 'update' : 'add')
      if (isEditMode.value) {
        exclusionDialog.value = false
      } else {
        resetExclusionDialogState()
        dialogOpenSeq.value += 1
        nextTick(() => exclusionFormRef.value?.resetValidation?.())
      }
      await getData()
    }
  } catch (err) {
    console.error('فشل حفظ المحذوفات:', err)
    if (err?.response?.status === 409 || err?.response?.data?.code === 'DUPLICATE_NO_CHANGES') {
      proxy?.$snack?.('dublicateData', {
        message: err?.response?.data?.message || 'هذه المحذوفات مسجّلة مسبقاً بنفس البيانات دون أي تعديل.',
      })
      return
    }
    if (proxy?.$alert) {
      proxy.$alert('errorData', { message: err?.response?.data?.message || err.message || 'فشل حفظ المحذوفات' })
    }
  } finally {
    saving.value = false
  }
}
</script>

<style scoped>
.qb-curriculum-exclusions-v4 {
  animation: fadeIn 0.3s ease-in-out;
}

.main-card {
  background: rgb(var(--v-theme-surface)) !important;
  border: 1px solid rgba(var(--v-border-color), 0.12);
  box-shadow: 0 4px 15px rgba(0, 0, 0, 0.03);
}

.border-subtle {
  border: 1px solid rgba(var(--v-border-color), 0.12);
}

.border-b-subtle {
  border-bottom: 1px solid rgba(var(--v-border-color), 0.12);
}

.border-t-subtle {
  border-top: 1px solid rgba(var(--v-border-color), 0.12);
}

.tree-summary-bar {
  background: rgb(var(--v-theme-surface)) !important;
  border: 1px solid rgba(var(--v-theme-on-surface), 0.1);
  box-shadow: 0 4px 14px -4px rgba(15, 23, 42, 0.06);
}
.ce-metrics-strip { gap: 4px 0; }
.ce-metric-item {
  display: inline-flex; align-items: center; gap: 6px; padding: 4px 12px;
  border-inline-end: 1px solid rgba(var(--v-theme-on-surface), 0.09);
  font-size: 0.82rem;
}
.ce-metric-item:last-child { border-inline-end: none; }
.ce-metric-num { font-weight: 700; color: rgb(var(--v-theme-on-surface)); }
.ce-metric-lbl { font-size: 0.78rem; color: rgba(var(--v-theme-on-surface), 0.65); }
.units-scroll-list {
  max-height: 460px;
  overflow-y: auto;
  overscroll-behavior: contain;
}
.unit-card {
  flex-shrink: 0;
  background: rgb(var(--v-theme-surface)) !important;
  border: 1px solid rgba(var(--v-theme-on-surface), 0.1) !important;
  box-shadow: 0 4px 14px -4px rgba(15, 23, 42, 0.06);
  overflow: hidden;
}
.unit-card__header { background: rgba(var(--v-theme-on-surface), 0.015); transition: background-color 0.2s ease; }
.unit-card__header:hover { background: rgba(var(--v-theme-primary), 0.03); }
.unit-chevron { transition: transform 0.22s ease; }
.unit-chevron.is-open { transform: rotate(180deg); }
.unit-card--excluded {
  border-color: rgba(var(--v-theme-error), 0.28) !important;
  border-inline-start: 3px solid rgb(var(--v-theme-error)) !important;
}
.lesson-item { background: rgb(var(--v-theme-surface)); user-select: none; }
.lesson-item--included:hover { background: rgba(var(--v-theme-primary), 0.035); }
.lesson-item--excluded {
  background: rgba(var(--v-theme-error), 0.035) !important;
  border-color: rgba(var(--v-theme-error), 0.22) !important;
}

.cursor-pointer { cursor: pointer; }
.gap-1 { gap: 4px; }
.gap-2 { gap: 8px; }
.gap-3 { gap: 12px; }
.gap-4 { gap: 16px; }
@keyframes fadeIn { from { opacity: 0; transform: translateY(6px); } to { opacity: 1; transform: translateY(0); } }
</style>
