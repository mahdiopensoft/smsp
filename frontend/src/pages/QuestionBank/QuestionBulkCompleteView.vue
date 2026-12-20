<template>
  <div class="qb-bulk-complete-page-v4">
    <!-- Filters Control Bar (Consistent with QuestionBankView) -->
    <filter-fields label="خيارات التصفية والبحث المتقدم" class="main-card border-0 pa-5 rounded-2xl mb-5">
      <v-row dense class="align-center">
        <!-- Institution Type Selector -->
        <auto-list
          v-model="filterInstitutionType"
          name="LocalTextOption"
          :objects="institutionTypeOptions"
          cols="3"
          label="نوع المؤسسة التعليمية"
          icon="domain"
          :add="false"
          @update:model-value="onInstitutionTypeChange"
        />

        <template v-if="filterInstitutionType">
          <!-- School Cascading Filters -->
          <template v-if="filterInstitutionType === 'school'">
            <auto-list
              v-model="filterStage"
              name="Stage"
              label="المرحلة الدراسية"
              cols="3"
              :add="false"
              @update:model-value="onFilterStageChange"
            />
            <auto-list
              :key="`bc-f-ct-${filterStage || 'none'}-${filterSectorKey}`"
              v-model="filterClassTrack"
              name="ClassTrackByStage"
              :param="filterStage"
              label="الصف والمسار المدرسي"
              cols="3"
              :add="false"
              :disabled="!filterStage"
              @update:model-value="onFilterClassTrackChange"
            />
            <auto-list
              :key="`bc-f-subj-${filterStage || 'none'}-${filterClassTrack || 'none'}-${filterSectorKey}`"
              v-model="filterSubject"
              name="Subject"
              :param="filterSchoolSubjectParam"
              label="المادة الدراسية"
              cols="3"
              :add="false"
              @update:model-value="onFilterSubjectChange"
            />
          </template>

          <!-- University Cascading Filters -->
          <template v-if="filterInstitutionType === 'university'">
            <auto-list
              v-model="filterCollege"
              name="College"
              label="الكلية الجامعية"
              cols="3"
              :add="false"
              @update:model-value="onFilterCollegeChange"
            />
            <auto-list
              :key="`bc-f-dept-${filterCollege || 'none'}-${filterSectorKey}`"
              v-model="filterDepartment"
              name="DepartmentByCollege"
              :param="filterCollege"
              label="القسم الأكاديمي"
              cols="3"
              :add="false"
              :disabled="!filterCollege"
              @update:model-value="onFilterDepartmentChange"
            />
            <auto-list
              :key="`bc-f-spec-${filterDepartment || 'none'}-${filterSectorKey}`"
              v-model="filterSpecialization"
              name="Specialization"
              :param="filterDepartment"
              label="التخصص والبرنامج"
              cols="3"
              :add="false"
              :disabled="!filterDepartment"
              @update:model-value="onFilterSpecializationChange"
            />
            <auto-list
              :key="`bc-f-ss-${filterSpecialization || 'none'}-${filterSectorKey}`"
              v-model="filterSemesterSubject"
              name="SemesterSubject"
              :param="filterSpecialization"
              label="مقرر الفصل الجامعي"
              cols="3"
              :add="false"
              @update:model-value="onFilterSemesterSubjectChange"
            />
          </template>

          <!-- Institute Cascading Filters -->
          <template v-if="filterInstitutionType === 'institute'">
            <auto-list
              v-model="filterInstituteField"
              name="InstituteField"
              label="المجال المهني"
              cols="3"
              :add="false"
              @update:model-value="onFilterInstituteFieldChange"
            />
            <auto-list
              :key="`bc-f-ies-${filterInstituteField || 'none'}-${filterSectorKey}`"
              v-model="filterInstituteEducationSystem"
              name="InstituteEducationSystem"
              :param="filterInstituteField"
              label="نظام التعليم"
              cols="3"
              :add="false"
              :disabled="!filterInstituteField"
              @update:model-value="onFilterInstituteEduChange"
            />
            <auto-list
              :key="`bc-f-ispec-${filterInstituteField || 'none'}-${filterInstituteEducationSystem || 'none'}-${filterSectorKey}`"
              v-model="filterInstituteSpecialization"
              name="InstituteSpecialization"
              :param="filterInstituteSpecParam"
              label="التخصص المهني"
              cols="3"
              :add="false"
              :disabled="!filterInstituteEducationSystem"
              @update:model-value="onFilterInstituteSpecChange"
            />
            <auto-list
              :key="`bc-f-isubj-${filterInstituteField || 'none'}-${filterSectorKey}`"
              v-model="filterInstituteSubject"
              name="InstituteSubject"
              :param="filterInstituteSubjectParam"
              label="المادة التدريبية"
              cols="3"
              :add="false"
              @update:model-value="onFilterInstituteSubjectChange"
            />
          </template>

          <!-- Shared Unit & Lesson Filters -->
          <auto-list
            :key="`bc-f-unit-${filterInstitutionType}-${filterSectorKey}`"
            v-model="filterUnit"
            name="UnitBySubject"
            :param="filterUnitParam"
            :label="filterInstitutionType === 'university' ? 'مفردة المقرر' : (filterInstitutionType === 'institute' ? 'الوحدة التدريبية' : 'الوحدة الدراسية')"
            cols="3"
            :add="false"
            :disabled="filterInstitutionType === 'university' ? !filterSemesterSubject : (filterInstitutionType === 'institute' ? !filterInstituteSubject : !filterSubject)"
            @update:model-value="filterLesson = null"
          />
          <auto-list
            :key="`bc-f-lesson-${filterInstitutionType}-${filterUnit || 'none'}-${filterSectorKey}`"
            v-model="filterLesson"
            name="LessonByUnit"
            :param="filterLessonParam"
            :label="filterInstitutionType === 'university' ? 'المحاضرة' : (filterInstitutionType === 'institute' ? 'الدرس العملي' : 'الدرس')"
            cols="3"
            :add="false"
            :disabled="!filterUnit"
          />
        </template>

        <!-- General Filters -->
        <auto-list v-model="filterDifficulty" name="Difficulty" label="مستوى الصعوبة" cols="3" :add="false" />

        <auto-list
          v-model="filterBloom"
          name="LocalOption"
          :objects="bloomOptions"
          cols="3"
          label="مستوى بلوم"
          icon="brain"
          :add="false"
        />

        <auto-list
          v-model="filterReadiness"
          name="LocalOption"
          :objects="readinessOptions"
          cols="3"
          label="حالة الاكتمال"
          icon="filter-check-outline"
          :add="false"
        />

        <!-- Filter Actions -->
        <v-col cols="auto" class="d-flex align-center gap-2">
          <custom-btn
            type="show"
            label="عرض"
            color="primary"
            class="font-weight-bold px-6 mb-6"
            :click="applyFilters"
          />
          <custom-btn
            type="cancel_filter"
            :click="resetFilters"
            variant="tonal"
            color="error"
            label="إلغاء الفلترة"
            class="font-weight-bold mb-6"
          />
        </v-col>
      </v-row>
    </filter-fields>

    <!-- Main Data Table (Uses native custom-data-table selection & general operations delete) -->
    <div class="main-card rounded-2xl overflow-hidden mb-8">
      <custom-data-table
        v-model="selectedQuestions"
        :headers="headers"
        :items="tableItems"
        :getData="getData"
        :customLoading="loading"
        class="bg-transparent bc-data-table"
        delItem="api/bank/bulk-complete/"
        :canSelectDelete="true"
        :delRefresh="true"
        :hasFilter="false"
        :log="false"
        :restore="false"
        :showSelect="true"
        :actionList="getRowActionList"
      >
        <template #header-actions>
          <div class="d-flex align-center flex-wrap gap-2">
            <!-- Grouped Assign Actions Menu -->
            <v-menu location="bottom end" offset="6">
              <template #activator="{ props: menuProps }">
                <v-btn
                  v-bind="menuProps"
                  color="primary"
                  variant="tonal"
                  rounded="lg"
                  height="38"
                  prepend-icon="mdi-layers-edit"
                  append-icon="mdi-chevron-down"
                  class="font-weight-bold px-3"
                  :disabled="selectedQuestions.length === 0"
                >
                  تعيين البيانات
                  <span v-if="selectedQuestions.length > 0" class="ms-1">({{ selectedQuestions.length }})</span>
                </v-btn>
              </template>
              <v-card rounded="xl" elevation="8" class="bc-bulk-menu-card pa-2" min-width="265">
                <v-list density="compact" class="pa-0 bg-transparent">
                  <v-list-item rounded="lg" class="mb-1" @click="openAssignDialog('curriculum')">
                    <template #prepend>
                      <v-avatar size="30" color="primary" variant="tonal" rounded="lg" class="me-2">
                        <v-icon size="17" color="primary">mdi-book-arrow-right-outline</v-icon>
                      </v-avatar>
                    </template>
                    <v-list-item-title class="text-body-2 font-weight-bold">تعيين المنهج والدرس</v-list-item-title>
                    <v-list-item-subtitle class="text-caption">ربط بالقطاع والمادة والوحدة والدرس</v-list-item-subtitle>
                  </v-list-item>

                  <v-list-item rounded="lg" class="mb-1" @click="openAssignDialog('bloom')">
                    <template #prepend>
                      <v-avatar size="30" color="primary" variant="tonal" rounded="lg" class="me-2">
                        <v-icon size="17" color="primary">mdi-brain</v-icon>
                      </v-avatar>
                    </template>
                    <v-list-item-title class="text-body-2 font-weight-bold">مستوى بلوم المعرفي</v-list-item-title>
                    <v-list-item-subtitle class="text-caption">تذكر، فهم، تطبيق، تحليل، تقييم، ابتكار</v-list-item-subtitle>
                  </v-list-item>

                  <v-list-item rounded="lg" @click="openAssignDialog('difficulty')">
                    <template #prepend>
                      <v-avatar size="30" color="primary" variant="tonal" rounded="lg" class="me-2">
                        <v-icon size="17" color="primary">mdi-gauge</v-icon>
                      </v-avatar>
                    </template>
                    <v-list-item-title class="text-body-2 font-weight-bold">مستوى الصعوبة</v-list-item-title>
                    <v-list-item-subtitle class="text-caption">سهل، متوسط، أو صعب</v-list-item-subtitle>
                  </v-list-item>
                </v-list>
              </v-card>
            </v-menu>

            <!-- Move to Draft -->
            <custom-btn
              type="add"
              label="ترحيل إلى مسودة"
              icon="mdi-check-all"
              color="primary"
              :disabled="selectedQuestions.length === 0"
              :loading="activating"
              :click="() => bulkActivate()"
            />
          </div>
        </template>

        <template #item-slot="{ item, key }">
          <!-- Question Content Snippet -->
          <template v-if="key === 'content'">
            <div class="py-1">
              <div
                class="font-weight-regular text-body-2 bc-snippet-cell cursor-pointer"
                @click="openPreviewDialog(item)"
                v-html="parseScientificMarkup(stripHtml(item.content))"
              />
              <div class="text-caption text-medium-emphasis mt-1 d-flex align-center gap-2 flex-wrap">
                <span class="font-mono">#{{ item.id }}</span>
                <span>•</span>
                <span>{{ getTypeText(item.questionType) }}</span>
                <template v-if="item.defaultMark">
                  <span>•</span>
                  <span>{{ formatMark(item.defaultMark) }}</span>
                </template>
              </div>
            </div>
          </template>

          <!-- Subject & Lesson -->
          <template v-else-if="key === 'curriculum'">
            <div>
              <div class="text-body-2 font-weight-regular">
                {{ item.subject_name || 'غير محدد' }}
              </div>
              <div
                class="text-caption mt-0.5"
                :class="hasLesson(item) ? 'text-medium-emphasis' : 'text-error'"
              >
                {{ hasLesson(item) ? getLessonDisplay(item) : 'الدرس غير محدد' }}
              </div>
            </div>
          </template>

          <!-- Bloom Level -->
          <template v-else-if="key === 'bloomLevel'">
            <span class="text-body-2 font-weight-medium">{{ item.bloomLevel || 'تذكر' }}</span>
          </template>

          <!-- Difficulty -->
          <template v-else-if="key === 'difficulty'">
            <v-chip
              size="x-small"
              :color="getDifficultyColor(item.difficulty)"
              variant="tonal"
              class="font-weight-bold"
            >
              {{ getDifficultyText(item.difficulty) }}
            </v-chip>
          </template>

          <!-- Readiness Status -->
          <template v-else-if="key === 'readiness'">
            <v-chip
              size="small"
              :color="hasLesson(item) ? 'success' : 'warning'"
              variant="tonal"
              class="font-weight-bold"
            >
              <v-icon start size="14">{{ hasLesson(item) ? 'mdi-check-circle-outline' : 'mdi-alert-circle-outline' }}</v-icon>
              {{ hasLesson(item) ? 'جاهز للترحيل' : 'ناقص الدرس' }}
            </v-chip>
          </template>
        </template>
      </custom-data-table>
    </div>

    <!-- Compact Bulk / Single Assignment Dialog -->
    <v-dialog v-model="assignDialog" max-width="560">
      <v-card rounded="xl" class="pa-5">
        <div class="d-flex align-center justify-space-between mb-4 pb-3 border-b">
          <div class="d-flex align-center gap-3">
            <v-avatar size="40" color="primary" variant="tonal" rounded="lg">
              <v-icon size="22" color="primary">
                {{ assignType === 'curriculum' ? 'mdi-sitemap-outline' : (assignType === 'bloom' ? 'mdi-brain' : 'mdi-gauge') }}
              </v-icon>
            </v-avatar>
            <div>
              <div class="text-subtitle-1 font-weight-black">{{ getAssignDialogTitle }}</div>
              <div class="text-caption text-medium-emphasis">
                تطبيق التغييرات على ({{ selectedQuestions.length }}) سؤال محدد
              </div>
            </div>
          </div>
          <v-btn icon="mdi-close" variant="text" size="small" @click="assignDialog = false" />
        </div>

        <!-- Curriculum Assign -->
        <div v-if="assignType === 'curriculum'">
          <div class="mb-4">
            <v-btn-toggle
              v-model="batchForm.institution_type"
              mandatory
              color="primary"
              variant="outlined"
              density="compact"
              rounded="lg"
              class="w-100 d-flex"
              @update:model-value="onBatchInstitutionTypeToggle"
            >
              <v-btn value="school" class="flex-grow-1 font-weight-bold text-caption px-2" style="min-width: 0;">
                <v-icon start size="15">mdi-school</v-icon>
                مدرسي
              </v-btn>
              <v-btn value="university" class="flex-grow-1 font-weight-bold text-caption px-2" style="min-width: 0;">
                <v-icon start size="15">mdi-domain</v-icon>
                جامعي
              </v-btn>
              <v-btn value="institute" class="flex-grow-1 font-weight-bold text-caption px-2" style="min-width: 0;">
                <v-icon start size="15">mdi-tools</v-icon>
                معاهد
              </v-btn>
            </v-btn-toggle>
          </div>

          <v-row dense>
            <!-- School -->
            <template v-if="batchForm.institution_type === 'school'">
              <auto-list
                v-model="batchForm.stageId"
                name="Stage"
                label="المرحلة الدراسية"
                cols="12"
                :add="false"
                @update:model-value="onBatchStageChange"
              />
              <auto-list
                :key="`bc-b-ct-${batchForm.stageId || 'none'}-${batchSectorKey}`"
                v-model="batchForm.classTrackId"
                name="ClassTrackByStage"
                :param="batchForm.stageId"
                label="الصف والمسار"
                cols="12"
                :add="false"
                :disabled="!batchForm.stageId"
                @update:model-value="onBatchClassTrackChange"
              />
              <auto-list
                :key="`bc-b-subj-${batchForm.stageId || 'none'}-${batchForm.classTrackId || 'none'}-${batchSectorKey}`"
                v-model="batchForm.subjectId"
                name="Subject"
                :param="batchSchoolSubjectParam"
                label="المادة الدراسية *"
                cols="12"
                :add="false"
                :disabled="!batchForm.classTrackId && !batchForm.stageId"
                @update:model-value="onBatchSubjectChange"
              />
            </template>

            <!-- University -->
            <template v-if="batchForm.institution_type === 'university'">
              <auto-list
                v-model="batchForm.collegeId"
                name="College"
                label="الكلية الجامعية"
                cols="12"
                :add="false"
                @update:model-value="onBatchCollegeChange"
              />
              <auto-list
                :key="`bc-b-dept-${batchForm.collegeId || 'none'}-${batchSectorKey}`"
                v-model="batchForm.departmentId"
                name="DepartmentByCollege"
                :param="batchForm.collegeId"
                label="القسم الأكاديمي"
                cols="12"
                :add="false"
                :disabled="!batchForm.collegeId"
                @update:model-value="onBatchDepartmentChange"
              />
              <auto-list
                :key="`bc-b-spec-${batchForm.departmentId || 'none'}-${batchSectorKey}`"
                v-model="batchForm.specializationId"
                name="Specialization"
                :param="batchForm.departmentId"
                label="التخصص والبرنامج"
                cols="12"
                :add="false"
                :disabled="!batchForm.departmentId"
                @update:model-value="onBatchSpecializationChange"
              />
              <auto-list
                :key="`bc-b-ss-${batchForm.specializationId || 'none'}-${batchSectorKey}`"
                v-model="batchForm.semesterSubjectId"
                name="SemesterSubject"
                :param="batchForm.specializationId"
                label="مقرر الفصل الجامعي *"
                cols="12"
                :add="false"
                @update:model-value="onBatchSemesterSubjectChange"
              />
            </template>

            <!-- Institute -->
            <template v-if="batchForm.institution_type === 'institute'">
              <auto-list
                v-model="batchForm.instituteFieldId"
                name="InstituteField"
                label="المجال المهني"
                cols="12"
                :add="false"
                @update:model-value="onBatchInstituteFieldChange"
              />
              <auto-list
                :key="`bc-b-ies-${batchForm.instituteFieldId || 'none'}-${batchSectorKey}`"
                v-model="batchForm.instituteEducationSystemId"
                name="InstituteEducationSystem"
                :param="batchForm.instituteFieldId"
                label="نظام التعليم"
                cols="12"
                :add="false"
                :disabled="!batchForm.instituteFieldId"
                @update:model-value="onBatchInstituteEduChange"
              />
              <auto-list
                :key="`bc-b-ispec-${batchForm.instituteFieldId || 'none'}-${batchForm.instituteEducationSystemId || 'none'}-${batchSectorKey}`"
                v-model="batchForm.instituteSpecializationId"
                name="InstituteSpecialization"
                :param="batchInstituteSpecParam"
                label="التخصص المهني"
                cols="12"
                :add="false"
                :disabled="!batchForm.instituteEducationSystemId"
                @update:model-value="onBatchInstituteSpecChange"
              />
              <auto-list
                :key="`bc-b-isubj-${batchForm.instituteFieldId || 'none'}-${batchSectorKey}`"
                v-model="batchForm.instituteSubjectId"
                name="InstituteSubject"
                :param="batchInstituteSubjectParam"
                label="المادة التدريبية *"
                cols="12"
                :add="false"
                @update:model-value="onBatchInstituteSubjectChange"
              />
            </template>

            <!-- Common: Unit & Lesson -->
            <auto-list
              :key="`bc-b-unit-${batchForm.institution_type}-${batchSectorKey}`"
              v-model="batchForm.unitId"
              name="UnitBySubject"
              :param="batchUnitParam"
              :label="batchForm.institution_type === 'university' ? 'مفردة / موضوع المقرر *' : (batchForm.institution_type === 'institute' ? 'الوحدة التدريبية *' : 'الوحدة الدراسية *')"
              cols="12"
              :add="false"
              :disabled="batchForm.institution_type === 'university' ? !batchForm.semesterSubjectId : (batchForm.institution_type === 'institute' ? !batchForm.instituteSubjectId : !batchForm.subjectId)"
              @update:model-value="batchForm.lessonId = null"
            />
            <auto-list
              :key="`bc-b-lesson-${batchForm.institution_type}-${batchForm.unitId || 'none'}-${batchSectorKey}`"
              v-model="batchForm.lessonId"
              name="LessonByUnit"
              :param="batchLessonParam"
              :label="batchForm.institution_type === 'university' ? 'المحاضرة / الدرس الأكاديمي *' : (batchForm.institution_type === 'institute' ? 'الدرس / التمرين العملي *' : 'الدرس المدرسي *')"
              cols="12"
              :add="false"
              :disabled="!batchForm.unitId"
            />
          </v-row>
        </div>

        <!-- Bloom Level Assign -->
        <div v-else-if="assignType === 'bloom'">
          <auto-list
            v-model="batchForm.bloomLevel"
            name="LocalOption"
            :objects="bloomOptions"
            cols="12"
            label="مستوى بلوم المعرفي *"
            icon="brain"
            :add="false"
          />
        </div>

        <!-- Difficulty Assign -->
        <div v-else-if="assignType === 'difficulty'">
          <auto-list
            v-model="batchForm.difficulty"
            name="LocalOption"
            :objects="difficultyOptions"
            cols="12"
            label="مستوى الصعوبة التقديرية *"
            icon="speedometer"
            :add="false"
          />
        </div>

        <div class="d-flex align-center justify-end gap-2 pt-4 mt-2 border-t">
          <custom-btn
            type="cancel"
            :click="() => assignDialog = false"
            variant="text"
            label="إلغاء"
            class="font-weight-bold"
          />
          <custom-btn
            type="add"
            :click="submitBatchAssign"
            :loading="savingBatch"
            color="primary"
            label="تطبيق التغييرات"
            class="font-weight-bold px-5"
          />
        </div>
      </v-card>
    </v-dialog>

    <!-- Compact Official Question Preview Dialog -->
    <v-dialog v-model="previewDialog" max-width="760">
      <v-card v-if="previewQuestion" rounded="xl" class="pa-5">
        <div class="d-flex align-center justify-space-between mb-4 pb-3 border-b">
          <div class="d-flex align-center gap-3">
            <v-avatar size="40" color="primary" variant="tonal" rounded="lg">
              <v-icon size="22" color="primary">mdi-file-document-outline</v-icon>
            </v-avatar>
            <div>
              <div class="d-flex align-center gap-2">
                <span class="text-subtitle-1 font-weight-black">معاينة السؤال المستورد</span>
                <v-chip size="x-small" color="primary" variant="tonal" class="font-mono font-weight-black">
                  #{{ previewQuestion.id }}
                </v-chip>
              </div>
              <div class="text-caption text-medium-emphasis">
                {{ getTypeText(previewQuestion.questionType) }}
                <span v-if="previewQuestion.subject_name"> • {{ previewQuestion.subject_name }}</span>
                <span v-if="hasLesson(previewQuestion)"> • {{ getLessonDisplay(previewQuestion) }}</span>
              </div>
            </div>
          </div>
          <v-btn icon="mdi-close" variant="text" size="small" @click="previewDialog = false" />
        </div>

        <!-- High-Contrast Specifications Ribbon -->
        <div class="d-flex flex-wrap gap-2 mb-4">
          <v-chip :color="hasLesson(previewQuestion) ? 'success' : 'warning'" variant="tonal" size="small" class="font-weight-bold">
            <v-icon start size="14">{{ hasLesson(previewQuestion) ? 'mdi-check-circle-outline' : 'mdi-alert-circle-outline' }}</v-icon>
            {{ hasLesson(previewQuestion) ? 'جاهز للترحيل' : 'ناقص الدرس' }}
          </v-chip>
          <v-chip :color="getDifficultyColor(previewQuestion.difficulty)" variant="tonal" size="small" class="font-weight-bold">
            الصعوبة: {{ getDifficultyText(previewQuestion.difficulty) }}
          </v-chip>
          <v-chip color="primary" variant="tonal" size="small" class="font-weight-bold">
            <v-icon start size="14">mdi-brain</v-icon>
            {{ previewQuestion.bloomLevel || 'تذكر' }}
          </v-chip>
          <v-chip v-if="previewQuestion.defaultMark" color="secondary" variant="tonal" size="small" class="font-weight-bold">
            {{ formatMark(previewQuestion.defaultMark) }}
          </v-chip>
        </div>

        <!-- Question Body -->
        <div class="bc-preview-body pa-4 rounded-xl mb-4 border">
          <div
            class="text-body-1 font-weight-bold"
            style="line-height: 1.9;"
            v-html="parseScientificMarkup(previewQuestion.content)"
          />
        </div>

        <!-- Answers / Options (2-column grid for Choice, Cards for T/F, Model Answer for Essay) -->
        <div v-if="previewQuestion.options && previewQuestion.options.length" class="mb-4">
          <v-row dense>
            <v-col v-for="(ans, idx) in previewQuestion.options" :key="ans.id || idx" cols="12" sm="6">
              <div
                class="bc-option-card pa-3 rounded-xl d-flex align-center justify-space-between gap-2 border"
                :class="ans.isTrue ? 'is-correct' : ''"
              >
                <div class="d-flex align-center gap-2 overflow-hidden">
                  <v-avatar size="26" :color="ans.isTrue ? 'success' : 'primary'" :variant="ans.isTrue ? 'flat' : 'tonal'" class="text-caption font-weight-bold flex-shrink-0">
                    {{ getOptionLetter(idx) }}
                  </v-avatar>
                  <span class="text-body-2" :class="{ 'font-weight-bold text-success': ans.isTrue }" v-html="parseScientificMarkup(ans.text)" />
                </div>
                <v-icon v-if="ans.isTrue" size="18" color="success">mdi-check-circle</v-icon>
              </div>
            </v-col>
          </v-row>
        </div>

        <div v-else-if="previewQuestion.isTrue !== null && previewQuestion.isTrue !== undefined" class="d-flex gap-3 mb-4">
          <div class="bc-option-card pa-3 rounded-xl flex-grow-1 border d-flex align-center justify-space-between" :class="{ 'is-correct': previewQuestion.isTrue }">
            <span class="font-weight-bold text-body-2">صواب (True)</span>
            <v-icon v-if="previewQuestion.isTrue" size="18" color="success">mdi-check-circle</v-icon>
          </div>
          <div class="bc-option-card pa-3 rounded-xl flex-grow-1 border d-flex align-center justify-space-between" :class="{ 'is-correct': !previewQuestion.isTrue }">
            <span class="font-weight-bold text-body-2">خطأ (False)</span>
            <v-icon v-if="!previewQuestion.isTrue" size="18" color="success">mdi-check-circle</v-icon>
          </div>
        </div>

        <div v-else-if="previewQuestion.answerText" class="bc-option-card is-correct pa-4 rounded-xl border mb-4">
          <div class="text-caption font-weight-bold text-success mb-1">الإجابة النموذجية المرجعية:</div>
          <div class="text-body-2" style="line-height: 1.8;" v-html="parseScientificMarkup(previewQuestion.answerText)" />
        </div>

        <div class="d-flex align-center justify-space-between flex-wrap gap-2 pt-3 border-t">
          <custom-btn
            type="cancel"
            :click="() => previewDialog = false"
            variant="text"
            label="إغلاق"
            class="font-weight-bold"
          />
          <div class="d-flex align-center gap-2">
            <custom-btn
              type="update"
              label="تعديل في المحرر"
              variant="outlined"
              color="primary"
              class="font-weight-bold"
              :click="() => { const q = previewQuestion; previewDialog = false; editInBuilder(q); }"
            />
            <custom-btn
              type="show"
              label="تعيين المنهج والدرس"
              icon="mdi-book-arrow-right-outline"
              color="primary"
              variant="flat"
              class="font-weight-bold"
              :click="() => { const q = previewQuestion; previewDialog = false; openSingleAssign(q); }"
            />
          </div>
        </div>
      </v-card>
    </v-dialog>
  </div>
</template>

<script>
import { bankService } from '@/services/bankService'
import { parseScientificMarkup, ensureKaTeXLoaded } from '@/utils/scientificRenderer'

export default {
  name: 'QuestionBulkCompleteView',

  data() {
    return {
      loading: false,
      activating: false,
      savingBatch: false,

      // Table & Pagination state
      tableItems: { results: [], pagination: {} },
      selectedQuestions: [],
      currentPage: 1,
      itemsPerPage: 10,
      lastTableSearch: '',
      lastSortBy: '',
      requestSeq: 0,

      // Filters
      filterSectorKey: 0,
      filterInstitutionType: null,
      institutionTypeOptions: [
        { text: 'تعليم مدرسي', value: 'school', icon: 'mdi-school' },
        { text: 'تعليم جامعي', value: 'university', icon: 'mdi-domain' },
        { text: 'معاهد وتدريب مهني', value: 'institute', icon: 'mdi-tools' },
      ],
      filterStage: null,
      filterClassTrack: null,
      filterCollege: null,
      filterDepartment: null,
      filterSpecialization: null,
      filterSemesterSubject: null,
      filterInstituteField: null,
      filterInstituteEducationSystem: null,
      filterInstituteSpecialization: null,
      filterInstituteSubject: null,
      filterSubject: null,
      filterUnit: null,
      filterLesson: null,
      filterDifficulty: null,
      filterBloom: null,
      filterReadiness: null,

      bloomOptions: [
        { title: 'تذكر', value: 'تذكر' },
        { title: 'فهم', value: 'فهم' },
        { title: 'تطبيق', value: 'تطبيق' },
        { title: 'تحليل', value: 'تحليل' },
        { title: 'تقييم', value: 'تقييم' },
        { title: 'ابتكار', value: 'ابتكار' },
      ],
      difficultyOptions: [
        { title: 'سهل', value: 1 },
        { title: 'متوسط', value: 2 },
        { title: 'صعب', value: 3 },
      ],
      readinessOptions: [
        { title: 'جاهز للترحيل (محدد الدرس)', value: 'ready' },
        { title: 'ناقص (غير محدد الدرس)', value: 'missing' },
      ],

      // Dialogs
      assignDialog: false,
      assignType: 'curriculum', // 'curriculum' | 'bloom' | 'difficulty'
      previewDialog: false,
      previewQuestion: null,

      // Assign Form State
      batchSectorKey: 0,
      batchForm: {
        institution_type: 'school',
        stageId: null,
        classTrackId: null,
        subjectId: null,
        collegeId: null,
        departmentId: null,
        specializationId: null,
        semesterSubjectId: null,
        instituteFieldId: null,
        instituteEducationSystemId: null,
        instituteSpecializationId: null,
        instituteSubjectId: null,
        unitId: null,
        lessonId: null,
        bloomLevel: 'تطبيق',
        difficulty: 2,
      },

      // Table Headers (Selection handled natively by custom-data-table showSelect)
      headers: [
        { title: 'السؤال', key: 'content', sortable: false, minWidth: '240px' },
        { title: 'المادة والدرس', key: 'curriculum', sortable: false, minWidth: '180px' },
        { title: 'مستوى بلوم', key: 'bloomLevel', sortable: true, width: '115px', align: 'center' },
        { title: 'الصعوبة', key: 'difficulty', sortable: true, width: '100px', align: 'center' },
        { title: 'حالة الاكتمال', key: 'readiness', sortable: false, width: '140px', align: 'center' },
      ],
    }
  },

  computed: {
    filterSchoolSubjectParam() {
      const p = {}
      if (this.filterInstitutionType) p.institution_type = this.filterInstitutionType
      if (this.filterClassTrack) p.class_track = this.filterClassTrack
      else if (this.filterStage) p.stage = this.filterStage
      return Object.keys(p).length ? p : null
    },

    filterInstituteSpecParam() {
      const p = {}
      if (this.filterInstituteField) p.field = this.filterInstituteField
      if (this.filterInstituteEducationSystem) p.education_system = this.filterInstituteEducationSystem
      return Object.keys(p).length ? p : null
    },

    filterInstituteSubjectParam() {
      return this.filterInstituteField ? { field: this.filterInstituteField } : null
    },

    filterUnitParam() {
      if (this.filterInstitutionType === 'university') {
        return this.filterSemesterSubject
          ? { institution_type: 'university', semester_subject: this.filterSemesterSubject }
          : null
      }
      if (this.filterInstitutionType === 'institute') {
        return this.filterInstituteSubject
          ? { institution_type: 'institute', institute_subject: this.filterInstituteSubject }
          : null
      }
      if (this.filterSubject) {
        return {
          institution_type: 'school',
          school_subject: this.filterSubject,
          ...(this.filterClassTrack ? { class_track: this.filterClassTrack } : {}),
        }
      }
      return null
    },

    filterLessonParam() {
      if (!this.filterUnit) return null
      return {
        unit: this.filterUnit,
        institution_type: this.filterInstitutionType || 'school',
      }
    },

    batchSchoolSubjectParam() {
      const p = { institution_type: 'school' }
      if (this.batchForm.classTrackId) p.class_track = this.batchForm.classTrackId
      else if (this.batchForm.stageId) p.stage = this.batchForm.stageId
      else return null
      return p
    },

    batchInstituteSpecParam() {
      const p = {}
      if (this.batchForm.instituteFieldId) p.field = this.batchForm.instituteFieldId
      if (this.batchForm.instituteEducationSystemId) p.education_system = this.batchForm.instituteEducationSystemId
      return Object.keys(p).length ? p : null
    },

    batchInstituteSubjectParam() {
      return this.batchForm.instituteFieldId ? { field: this.batchForm.instituteFieldId } : null
    },

    batchUnitParam() {
      if (this.batchForm.institution_type === 'university') {
        return this.batchForm.semesterSubjectId
          ? { institution_type: 'university', semester_subject: this.batchForm.semesterSubjectId }
          : null
      }
      if (this.batchForm.institution_type === 'institute') {
        return this.batchForm.instituteSubjectId
          ? { institution_type: 'institute', institute_subject: this.batchForm.instituteSubjectId }
          : null
      }
      if (this.batchForm.subjectId) {
        return {
          institution_type: 'school',
          school_subject: this.batchForm.subjectId,
          ...(this.batchForm.classTrackId ? { class_track: this.batchForm.classTrackId } : {}),
        }
      }
      return null
    },

    batchLessonParam() {
      if (!this.batchForm.unitId) return null
      return {
        unit: this.batchForm.unitId,
        institution_type: this.batchForm.institution_type || 'school',
      }
    },

    getAssignDialogTitle() {
      if (this.assignType === 'curriculum') return 'تعيين المنهج والوحدة والدرس'
      if (this.assignType === 'bloom') return 'تعيين مستوى بلوم المعرفي'
      if (this.assignType === 'difficulty') return 'تعيين مستوى الصعوبة التقديرية'
      return 'تعيين جماعي'
    },
  },

  mounted() {
    ensureKaTeXLoaded()
  },

  methods: {
    buildFilterParams() {
      const qp = {}
      if (this.filterInstitutionType) qp.institution_type = this.filterInstitutionType
      if (this.filterStage) qp.stage = this.filterStage
      if (this.filterClassTrack) qp.class_track = this.filterClassTrack
      if (this.filterCollege) qp.college = this.filterCollege
      if (this.filterDepartment) qp.department = this.filterDepartment
      if (this.filterInstitutionType === 'institute') {
        if (this.filterInstituteField) qp.institute_field = this.filterInstituteField
        if (this.filterInstituteEducationSystem) qp.institute_education_system = this.filterInstituteEducationSystem
        if (this.filterInstituteSpecialization) qp.institute_specialization = this.filterInstituteSpecialization
        if (this.filterInstituteSubject) qp.institute_subject = this.filterInstituteSubject
      } else {
        if (this.filterSpecialization) qp.specialization = this.filterSpecialization
        if (this.filterSemesterSubject) qp.semester_subject = this.filterSemesterSubject
        if (this.filterSubject) qp.subject = this.filterSubject
      }
      if (this.filterUnit) qp.unit = this.filterUnit
      if (this.filterLesson) qp.lesson = this.filterLesson
      if (this.filterDifficulty) qp.difficulty = this.filterDifficulty
      if (this.filterBloom) qp.bloom_level = this.filterBloom
      if (this.filterReadiness) qp.readiness = this.filterReadiness
      return qp
    },

    async getData(tableParams = null) {
      const reqId = ++this.requestSeq
      this.loading = true
      try {
        let queryParams = {}
        if (tableParams && tableParams.params) {
          // Properly unwrap custom-data-table nested params object
          queryParams = { ...tableParams.params, hasPagination: true }
          if (queryParams.page_size) {
            this.itemsPerPage = Number(queryParams.page_size) || 10
          }
          if (Object.prototype.hasOwnProperty.call(tableParams.params, 'search')) {
            this.lastTableSearch = String(tableParams.params.search || '').trim()
          }
          if (Object.prototype.hasOwnProperty.call(tableParams.params, 'sort_by')) {
            this.lastSortBy = tableParams.params.sort_by || ''
          }
        } else {
          queryParams = {
            page: this.currentPage,
            page_size: this.itemsPerPage,
            hasPagination: true,
          }
          if (this.lastTableSearch) queryParams.search = this.lastTableSearch
          if (this.lastSortBy) queryParams.sort_by = this.lastSortBy
        }

        const effectiveSearch = String(queryParams.search ?? '').trim()
        if (effectiveSearch) queryParams.search = effectiveSearch
        else delete queryParams.search

        if (queryParams.page) this.currentPage = Number(queryParams.page) || 1

        Object.assign(queryParams, this.buildFilterParams())

        const data = await bankService.getImportedList(queryParams)
        if (reqId !== this.requestSeq) return

        if (Array.isArray(data)) {
          this.tableItems = {
            results: data,
            pagination: { count: data.length, current_page: 1, num_pages: 1, page_size: this.itemsPerPage },
          }
        } else {
          this.tableItems = data || { results: [], pagination: {} }
        }
        this.selectedQuestions = []
      } catch (err) {
        if (err?.code === 'ERR_CANCELED' || err?.name === 'CanceledError') return
        if (reqId !== this.requestSeq) return
        console.error('Failed to load imported questions:', err?.message || err)
      } finally {
        if (reqId === this.requestSeq) {
          this.loading = false
        }
      }
    },

    async applyFilters() {
      this.currentPage = 1
      await this.getData()
    },

    resetFilters() {
      this.filterInstitutionType = null
      this.filterStage = null
      this.filterClassTrack = null
      this.filterCollege = null
      this.filterDepartment = null
      this.filterSpecialization = null
      this.filterSemesterSubject = null
      this.filterInstituteField = null
      this.filterInstituteEducationSystem = null
      this.filterInstituteSpecialization = null
      this.filterInstituteSubject = null
      this.filterSubject = null
      this.filterUnit = null
      this.filterLesson = null
      this.filterDifficulty = null
      this.filterBloom = null
      this.filterReadiness = null
      this.lastTableSearch = ''
      this.filterSectorKey += 1
      this.applyFilters()
    },

    // === FILTER CASCADE HANDLERS ===
    onInstitutionTypeChange() {
      this.filterStage = null
      this.filterClassTrack = null
      this.filterCollege = null
      this.filterDepartment = null
      this.filterSpecialization = null
      this.filterSemesterSubject = null
      this.filterInstituteField = null
      this.filterInstituteEducationSystem = null
      this.filterInstituteSpecialization = null
      this.filterInstituteSubject = null
      this.filterSubject = null
      this.filterUnit = null
      this.filterLesson = null
      this.filterSectorKey += 1
    },
    onFilterStageChange() {
      this.filterClassTrack = null
      this.filterSubject = null
      this.filterUnit = null
      this.filterLesson = null
    },
    onFilterClassTrackChange() {
      this.filterSubject = null
      this.filterUnit = null
      this.filterLesson = null
    },
    onFilterSubjectChange() {
      this.filterUnit = null
      this.filterLesson = null
    },
    onFilterCollegeChange() {
      this.filterDepartment = null
      this.filterSpecialization = null
      this.filterSemesterSubject = null
      this.filterUnit = null
      this.filterLesson = null
    },
    onFilterDepartmentChange() {
      this.filterSpecialization = null
      this.filterSemesterSubject = null
      this.filterUnit = null
      this.filterLesson = null
    },
    onFilterSpecializationChange() {
      this.filterSemesterSubject = null
      this.filterUnit = null
      this.filterLesson = null
    },
    onFilterSemesterSubjectChange() {
      this.filterUnit = null
      this.filterLesson = null
    },
    onFilterInstituteFieldChange() {
      this.filterInstituteEducationSystem = null
      this.filterInstituteSpecialization = null
      this.filterInstituteSubject = null
      this.filterUnit = null
      this.filterLesson = null
    },
    onFilterInstituteEduChange() {
      this.filterInstituteSpecialization = null
      this.filterInstituteSubject = null
      this.filterUnit = null
      this.filterLesson = null
    },
    onFilterInstituteSpecChange() {
      this.filterInstituteSubject = null
      this.filterUnit = null
      this.filterLesson = null
    },
    onFilterInstituteSubjectChange() {
      this.filterUnit = null
      this.filterLesson = null
    },

    // === ASSIGN DIALOG CASCADE HANDLERS ===
    onBatchInstitutionTypeToggle() {
      this.batchForm.stageId = null
      this.batchForm.classTrackId = null
      this.batchForm.subjectId = null
      this.batchForm.collegeId = null
      this.batchForm.departmentId = null
      this.batchForm.specializationId = null
      this.batchForm.semesterSubjectId = null
      this.batchForm.instituteFieldId = null
      this.batchForm.instituteEducationSystemId = null
      this.batchForm.instituteSpecializationId = null
      this.batchForm.instituteSubjectId = null
      this.batchForm.unitId = null
      this.batchForm.lessonId = null
      this.batchSectorKey += 1
    },
    onBatchStageChange() {
      this.batchForm.classTrackId = null
      this.batchForm.subjectId = null
      this.batchForm.unitId = null
      this.batchForm.lessonId = null
    },
    onBatchClassTrackChange() {
      this.batchForm.subjectId = null
      this.batchForm.unitId = null
      this.batchForm.lessonId = null
    },
    onBatchSubjectChange() {
      this.batchForm.unitId = null
      this.batchForm.lessonId = null
    },
    onBatchCollegeChange() {
      this.batchForm.departmentId = null
      this.batchForm.specializationId = null
      this.batchForm.semesterSubjectId = null
      this.batchForm.unitId = null
      this.batchForm.lessonId = null
    },
    onBatchDepartmentChange() {
      this.batchForm.specializationId = null
      this.batchForm.semesterSubjectId = null
      this.batchForm.unitId = null
      this.batchForm.lessonId = null
    },
    onBatchSpecializationChange() {
      this.batchForm.semesterSubjectId = null
      this.batchForm.unitId = null
      this.batchForm.lessonId = null
    },
    onBatchSemesterSubjectChange() {
      this.batchForm.unitId = null
      this.batchForm.lessonId = null
    },
    onBatchInstituteFieldChange() {
      this.batchForm.instituteEducationSystemId = null
      this.batchForm.instituteSpecializationId = null
      this.batchForm.instituteSubjectId = null
      this.batchForm.unitId = null
      this.batchForm.lessonId = null
    },
    onBatchInstituteEduChange() {
      this.batchForm.instituteSpecializationId = null
      this.batchForm.instituteSubjectId = null
      this.batchForm.unitId = null
      this.batchForm.lessonId = null
    },
    onBatchInstituteSpecChange() {
      this.batchForm.instituteSubjectId = null
      this.batchForm.unitId = null
      this.batchForm.lessonId = null
    },
    onBatchInstituteSubjectChange() {
      this.batchForm.unitId = null
      this.batchForm.lessonId = null
    },

    // === ROW ACTIONS ===
    getRowActionList(item) {
      const actions = [
        { title_ar: 'معاينة السؤال', title_en: 'Preview', click: () => this.openPreviewDialog(item) },
        { title_ar: 'تعيين المنهج والدرس', title_en: 'Assign Curriculum', click: () => this.openSingleAssign(item) },
        { title_ar: 'تعديل كامل في المحرر', title_en: 'Edit in Builder', click: () => this.editInBuilder(item) },
      ]
      if (this.hasLesson(item)) {
        actions.push({
          title_ar: 'ترحيل إلى مسودة',
          title_en: 'Move to Draft',
          click: () => this.bulkActivate([item.id]),
        })
      }
      return actions
    },

    editInBuilder(item) {
      this.$navigateTo({
        name: 'question-bank-new',
        blank: false,
        query: { id: item.id },
      })
    },

    openAssignDialog(type) {
      if (this.selectedQuestions.length === 0) {
        this.$alert('warning', { message: 'يرجى تحديد سؤال واحد على الأقل أولاً.' })
        return
      }
      this.assignType = type
      this.assignDialog = true
    },

    openSingleAssign(item) {
      this.selectedQuestions = [item.id]
      if (item.institution_type && item.institution_type !== this.batchForm.institution_type) {
        this.batchForm.institution_type = item.institution_type
        this.onBatchInstitutionTypeToggle()
      }
      this.assignType = 'curriculum'
      this.assignDialog = true
    },

    openPreviewDialog(item) {
      this.previewQuestion = item
      this.previewDialog = true
    },

    // === MUTATIONS ===
    async submitBatchAssign() {
      if (this.selectedQuestions.length === 0) {
        this.$alert('errorData', { message: 'يرجى تحديد الأسئلة المراد تعديلها أولاً.' })
        return
      }

      const payload = { question_ids: this.selectedQuestions }
      if (this.assignType === 'curriculum') {
        if (!this.batchForm.lessonId) {
          this.$alert('errorData', { message: 'يرجى تحديد الدرس المطلوب ربط الأسئلة به.' })
          return
        }
        payload.institution_type = this.batchForm.institution_type || 'school'
        payload.lesson_id = this.batchForm.lessonId
      } else if (this.assignType === 'bloom') {
        if (!this.batchForm.bloomLevel) {
          this.$alert('errorData', { message: 'يرجى اختيار مستوى بلوم المعرفي.' })
          return
        }
        payload.bloom_level = this.batchForm.bloomLevel
      } else if (this.assignType === 'difficulty') {
        if (!this.batchForm.difficulty) {
          this.$alert('errorData', { message: 'يرجى اختيار مستوى الصعوبة.' })
          return
        }
        payload.difficulty = this.batchForm.difficulty
      }

      this.savingBatch = true
      try {
        const res = await bankService.bulkAssignImported(payload)
        this.assignDialog = false
        this.$alert('success', { message: res?.message || 'تم تحديث بيانات الأسئلة بنجاح.' })
        await this.getData()
      } catch (err) {
        const resData = err?.response?.data
        const msg = resData?.message || resData?.error || resData?.detail || 'تعذّر حفظ التعيين الجماعي.'
        this.$alert('errorData', { message: msg })
        console.error('Batch assign error:', resData || err?.message || err)
      } finally {
        this.savingBatch = false
      }
    },

    async bulkActivate(explicitIds = null) {
      const targetIds = Array.isArray(explicitIds) ? explicitIds : this.selectedQuestions
      if (!targetIds.length) {
        this.$alert('warning', { message: 'يرجى تحديد الأسئلة المراد ترحيلها أولاً.' })
        return
      }

      this.activating = true
      try {
        const res = await bankService.bulkActivateImported({
          question_ids: targetIds,
        })
        this.$alert('success', { message: res?.message || 'تم ترحيل الأسئلة إلى مسودة بنجاح.' })
        await this.getData()
      } catch (err) {
        const resData = err?.response?.data
        const msg = resData?.message || resData?.error || resData?.detail || 'تعذّر ترحيل الأسئلة؛ تأكد من تعيين الدرس أولاً.'
        this.$alert('errorData', { message: msg })
        console.error('Activation error:', resData || err?.message || err)
      } finally {
        this.activating = false
      }
    },

    // === HELPERS ===
    hasLesson(item) {
      return Boolean(item && (item.school_lesson || item.institute_lesson || item.lesson))
    },

    getLessonDisplay(item) {
      if (!item) return ''
      if (item.lesson_name) return item.lesson_name
      const lid = item.school_lesson || item.institute_lesson || item.lesson
      return lid ? `درس #${lid}` : ''
    },

    parseScientificMarkup(raw) {
      return parseScientificMarkup(raw)
    },

    stripHtml(html) {
      if (!html) return ''
      const tmp = document.createElement('DIV')
      tmp.innerHTML = html
      return tmp.textContent || tmp.innerText || ''
    },

    getTypeText(type) {
      const map = {
        'Single Choice': 'اختيار مفرد',
        'Multiple Choice': 'اختيار متعدد',
        'True/False': 'صواب / خطأ',
        Essay: 'مقالي',
        'Fill in the Blanks': 'فراغات',
        Matching: 'مطابقة',
        Ordering: 'ترتيب',
        'Case Study': 'دراسة حالة',
        single_choice: 'اختيار مفرد',
        multiple_choice: 'اختيار متعدد',
        true_false: 'صواب / خطأ',
        essay: 'مقالي',
      }
      return map[type] || type || 'سؤال'
    },

    formatMark(val) {
      const n = Number(val)
      if (n === 1) return '1 درجة'
      if (n === 2) return 'درجتان'
      return `${val} درجات`
    },

    getOptionLetter(idx) {
      const letters = ['أ', 'ب', 'ج', 'د', 'هـ', 'و']
      return letters[idx] || String(idx + 1)
    },

    getDifficultyText(val) {
      const d = String(val ?? '').toLowerCase().trim()
      if (d === '1' || d === 'easy' || d === 'سهل') return 'سهل'
      if (d === '2' || d === 'medium' || d === 'متوسط') return 'متوسط'
      if (d === '3' || d === 'hard' || d === 'صعب') return 'صعب'
      return 'غير محدد'
    },

    getDifficultyColor(val) {
      const d = String(val ?? '').toLowerCase().trim()
      if (d === '1' || d === 'easy' || d === 'سهل') return 'success'
      if (d === '2' || d === 'medium' || d === 'متوسط') return 'warning'
      if (d === '3' || d === 'hard' || d === 'صعب') return 'error'
      return 'secondary'
    },
  },
}
</script>

<style scoped>
.qb-bulk-complete-page-v4 {
  color: rgb(var(--v-theme-on-surface));
}

.main-card {
  background: rgb(var(--v-theme-surface)) !important;
  border: 1px solid rgba(var(--v-border-color), 0.12) !important;
  box-shadow: 0 2px 10px rgba(15, 23, 42, 0.03);
}

.bc-bulk-menu-card {
  background: rgb(var(--v-theme-surface)) !important;
  border: 1px solid rgba(var(--v-border-color), 0.14);
}

.bc-snippet-cell {
  max-width: 320px;
  max-height: 2.9em;
  overflow: hidden;
  line-height: 1.5;
}

.bc-data-table :deep(th),
.bc-data-table :deep(td) {
  padding-inline: 10px !important;
}

.bc-preview-body {
  background: rgba(var(--v-theme-on-surface), 0.025);
  border-color: rgba(var(--v-border-color), 0.14) !important;
}

.bc-option-card {
  background: rgb(var(--v-theme-surface));
  border-color: rgba(var(--v-border-color), 0.14) !important;
}
.bc-option-card.is-correct {
  background: rgba(22, 163, 74, 0.07);
  border-color: rgba(22, 163, 74, 0.45) !important;
}
</style>
