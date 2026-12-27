<template>
            <v-form ref="step1Form">
              <!-- Master-Detail Layout for Step 1 -->
              <v-row class="step1-master-detail-row">
                <!-- ════════════════════════════════════════════════════════════ -->
                <!-- RIGHT COLUMN: SECTIONS SIDEBAR MENU (قائمة اليمين)            -->
                <!-- ════════════════════════════════════════════════════════════ -->
                <v-col cols="12" md="4" lg="4">
                  <div class="step1-sidebar-card pa-4 rounded-2xl border-subtle">
                    <div class="sidebar-header mb-3 pb-3 border-b-subtle d-flex align-center justify-space-between">
                      <h4 class="text-subtitle-1 font-weight-black mb-0 d-flex align-center gap-2">
                        <v-icon size="20" :color="validatedOnce && invalidSectionsCount > 0 ? 'error' : 'primary'">mdi-format-list-bulleted-square</v-icon>
                        أقسام إعداد الاختبار
                      </h4>
                      <v-chip
                        v-if="validatedOnce && invalidSectionsCount > 0"
                        size="x-small"
                        color="error"
                        variant="tonal"
                        label
                        class="font-weight-medium"
                      >
                        {{ invalidSectionsCount }} غير مكتمل
                      </v-chip>
                      <v-chip
                        v-else
                        size="x-small"
                        color="primary"
                        variant="tonal"
                        label
                        class="font-weight-medium"
                      >
                        {{ activeStep1Section }} / 3
                      </v-chip>
                    </div>

                    <!-- Navigation Items List -->
                    <div class="step1-nav-list d-flex flex-column gap-2">
                      <div
                        v-for="item in step1NavItems"
                        :key="item.id"
                        class="step1-nav-item pa-3 rounded-xl cursor-pointer"
                        :class="{
                          'is-active': activeStep1Section === item.id,
                          'has-error': validatedOnce && !isSectionValid(item.id)
                        }"
                        @click="$emit('update:activeStep1Section', item.id)"
                      >
                        <div class="d-flex align-center gap-3">
                          <v-avatar
                            size="36"
                            :color="validatedOnce && !isSectionValid(item.id) ? 'error' : (activeStep1Section === item.id ? item.color : 'surface-variant')"
                            :variant="activeStep1Section === item.id || (validatedOnce && !isSectionValid(item.id)) ? 'flat' : 'tonal'"
                            class="rounded-lg flex-shrink-0"
                          >
                            <v-icon size="18" :color="activeStep1Section === item.id || (validatedOnce && !isSectionValid(item.id)) ? 'white' : 'medium-emphasis'">
                              {{ validatedOnce && !isSectionValid(item.id) ? 'mdi-alert-circle' : item.icon }}
                            </v-icon>
                          </v-avatar>

                          <div class="flex-grow-1" style="min-width: 0;">
                            <div class="d-flex align-center justify-space-between gap-2">
                              <span
                                class="text-subtitle-2 font-weight-bold text-truncate d-block"
                                style="min-width: 0;"
                                :class="{
                                  'text-error': validatedOnce && !isSectionValid(item.id),
                                  'text-primary': activeStep1Section === item.id && (!validatedOnce || isSectionValid(item.id))
                                }"
                              >
                                {{ item.title }}
                              </span>
                              <v-chip
                                v-if="validatedOnce && !isSectionValid(item.id)"
                                size="x-small"
                                color="error"
                                variant="tonal"
                                label
                                class="font-weight-medium flex-shrink-0"
                              >
                                مطلوب
                              </v-chip>
                            </div>
                            <span class="text-caption text-medium-emphasis text-truncate d-block">
                              {{ item.desc }}
                            </span>
                          </div>
                        </div>
                      </div>
                    </div>
                  </div>
                </v-col>

                <!-- ════════════════════════════════════════════════════════════ -->
                <!-- LEFT COLUMN: ACTIVE SECTION CONTENT (المحتوى يظهر في القائمة اليسرى)-->
                <!-- ════════════════════════════════════════════════════════════ -->
                <v-col cols="12" md="8" lg="8" style="min-width: 0;">
                  <!-- Section 1: Academic Classification Scope -->
                  <div v-show="activeStep1Section === 1" class="section-group-card pa-6 rounded-2xl mb-6">
                    <div class="d-flex align-center gap-3 mb-4">
                      <v-avatar size="40" color="primary" variant="tonal" class="rounded-xl">
                        <v-icon size="22">mdi-school-outline</v-icon>
                      </v-avatar>
                      <div>
                        <h4 class="text-subtitle-1 font-weight-black mb-0">1. النطاق والتصنيف الأكاديمي</h4>
                        <span class="text-caption text-medium-emphasis">تحديد الفترة، القسم، الصف، والمادة أو المقرر المستهدف</span>
                      </div>
                    </div>

                    <!-- Modern Segmented Tabs for Institution Type -->
                    <div class="mb-5">
                      <div class="segmented-control rounded-xl pa-1 border-subtle d-flex flex-wrap gap-1">
                        <button type="button" class="segmented-control-btn" :class="{ 'is-active': exam.institution_type === 'school' }"
                          @click="exam.institution_type = 'school'; onInstitutionTypeToggle()">
                          <v-icon start size="18">mdi-school</v-icon>
                          <span>التعليم العام والمدرسي</span>
                        </button>
                        <button type="button" class="segmented-control-btn" :class="{ 'is-active': exam.institution_type === 'university' }"
                          @click="exam.institution_type = 'university'; onInstitutionTypeToggle()">
                          <v-icon start size="18">mdi-domain</v-icon>
                          <span>التعليم الجامعي والأكاديمي</span>
                        </button>
                        <button type="button" class="segmented-control-btn" :class="{ 'is-active': exam.institution_type === 'institute' }"
                          @click="exam.institution_type = 'institute'; onInstitutionTypeToggle()">
                          <v-icon start size="18">mdi-tools</v-icon>
                          <span>التعليم الفني والمهني</span>
                        </button>
                      </div>
                    </div>

                    <v-row dense>
                      <auto-list v-model="exam.yearId" name="AcademicYear" label="السنة الدراسية" placeholder="اختر السنة الدراسية" cols="4" :add="false"
                        :rules="requiredRule" />
                      <auto-list v-model="exam.examPeriodId" name="Period" :param="exam.institution_type" label="الفترة الامتحانية" placeholder="اختر الفترة الامتحانية" cols="4" :add="false"
                        :rules="requiredRule" />

                      <!-- 🏫 School Classification Fields -->
                      <template v-if="exam.institution_type === 'school'">
                        <auto-list v-model="exam.stageId" name="Stage" placeholder="اختر المرحلة الدراسية" cols="4" :add="false"
                          :rules="requiredRule" @update:model-value="() => { if (!isLoadingForEdit) { exam.classTrackId = null; exam.subjectId = null; } }" />
                        <auto-list v-model="exam.classTrackId" name="ClassTrackByStage" :param="exam.stageId" placeholder="اختر الصف والمسار"
                          cols="4" :add="false" :rules="requiredRule" :disabled="!exam.stageId" @update:model-value="() => { if (!isLoadingForEdit) { exam.subjectId = null; } }" />
                        <auto-list v-model="exam.subjectId" name="Subject" :param="exam.classTrackId || exam.stageId" placeholder="اختر المادة الدراسية" cols="4" :add="false"
                          :rules="requiredRule" :disabled="!exam.classTrackId && !exam.stageId" />
                      </template>

                      <!-- 🎓 University Classification Fields -->
                      <template v-else-if="exam.institution_type === 'university'">
                        <auto-list v-model="exam.collegeId" name="College" placeholder="اختر الكلية" cols="3" :add="false"
                          :rules="requiredRule" @update:model-value="() => { if (!isLoadingForEdit) { exam.departmentId = null; exam.specializationId = null; exam.semesterSubjectId = null; } }" />
                        <auto-list v-model="exam.departmentId" name="UniversitySection" :param="exam.collegeId" placeholder="اختر القسم الأكاديمي"
                          cols="3" :add="false" :rules="requiredRule" :disabled="!exam.collegeId"
                          @update:model-value="() => { if (!isLoadingForEdit) { exam.specializationId = null; exam.semesterSubjectId = null; } }" />
                        <auto-list v-model="exam.specializationId" name="Specialization" :param="exam.departmentId" placeholder="اختر التخصص الدراسي"
                          cols="3" :add="false" :rules="requiredRule" :disabled="!exam.departmentId"
                          @update:model-value="() => { if (!isLoadingForEdit) { exam.semesterSubjectId = null; } }" />
                        <auto-list v-model="exam.semesterSubjectId" name="SemesterSubjectBySpec" :param="exam.specializationId"
                          placeholder="اختر المقرر الدراسي" cols="3" :add="false" :rules="requiredRule"
                          :disabled="!exam.specializationId" />
                      </template>

                      <!-- 🏢 Institute & Vocational Training Classification Fields -->
                      <template v-else-if="exam.institution_type === 'institute'">
                        <auto-list v-model="exam.instituteFieldId" name="InstituteField" placeholder="اختر المجال المهني" cols="3" :add="false"
                          :rules="requiredRule"
                          @update:model-value="() => { if (!isLoadingForEdit) { exam.instituteSpecializationId = null; exam.instituteCurriculumId = null; exam.instituteSubjectId = null; } }" />
                        <auto-list v-model="exam.instituteEducationSystemId" name="InstituteEducationSystem" placeholder="اختر النظام التعليمي"
                          cols="3" :add="false" :rules="requiredRule"
                          @update:model-value="() => { if (!isLoadingForEdit) { exam.instituteSpecializationId = null; exam.instituteCurriculumId = null; exam.instituteSubjectId = null; } }" />
                        <auto-list
                          v-model="exam.instituteSpecializationId"
                          name="InstituteSpecialization"
                          :param="exam.instituteFieldId && exam.instituteEducationSystemId ? `${exam.instituteFieldId}_${exam.instituteEducationSystemId}` : null"
                          placeholder="اختر التخصص المهني"
                          cols="3"
                          :add="false"
                          :rules="requiredRule"
                          :disabled="!exam.instituteFieldId || !exam.instituteEducationSystemId"
                          @update:model-value="() => { if (!isLoadingForEdit) { exam.instituteCurriculumId = null; exam.instituteSubjectId = null; } }"
                        />
                        <auto-list
                          v-model="exam.instituteCurriculumId"
                          name="InstituteCurriculum"
                          :param="exam.instituteSpecializationId"
                          placeholder="اختر الخطة الدراسية / المنهج"
                          cols="3"
                          :add="false"
                          :rules="requiredRule"
                          :disabled="!exam.instituteSpecializationId"
                          @update:model-value="() => { if (!isLoadingForEdit) { exam.instituteSubjectId = null; } }"
                        />
                        <auto-list
                          v-model="exam.instituteSubjectId"
                          name="InstituteSubject"
                          :param="exam.instituteCurriculumId"
                          placeholder="اختر المادة التدريبية"
                          cols="3"
                          :add="false"
                          :rules="requiredRule"
                          :disabled="!exam.instituteCurriculumId"
                        />
                      </template>
                    </v-row>

                    <!-- Live Subject Bank Availability Summary (calm & honest before moving to Step 2) -->
                    <v-alert
                      v-if="hasSelectedSubject"
                      :type="subjectStatusType"
                      variant="tonal"
                      density="compact"
                      rounded="lg"
                      class="mt-4 text-caption"
                    >
                      <div class="d-flex align-center justify-space-between flex-wrap gap-2">
                        <div class="d-flex align-center gap-2">
                          <v-progress-circular v-if="availabilityLoading" indeterminate size="14" width="2" />
                          <span v-if="availabilityLoading">جاري فحص وحدات ورصيد بنك الأسئلة لهذه المادة...</span>
                          <span v-else-if="subjectUnitsCount === 0">
                            لا توجد وحدات دراسية مسجّلة لهذه المادة في الصف المحدد — أضف الوحدات أولاً أو اختر مادة أخرى.
                          </span>
                          <span v-else-if="subjectTotalApproved === 0">
                            توجد <strong>{{ subjectUnitsCount }}</strong> وحدات، لكن <strong>0 سؤال معتمد</strong> في بنك الأسئلة لهذه المادة حالياً.
                          </span>
                          <span v-else>
                            الرصيد المتاح: <strong>{{ subjectUnitsCount }}</strong> وحدة • <strong>{{ subjectTotalApproved }}</strong> سؤال معتمد
                            <template v-if="Number(exam.questionsCount) > subjectTotalApproved">
                              — عدد الأسئلة المطلوب (<strong>{{ exam.questionsCount }}</strong>) يتجاوز المتاح في البنك.
                            </template>
                          </span>
                        </div>
                        <div v-if="!availabilityLoading && subjectTotalApproved > 0" class="d-flex align-center gap-1 flex-wrap">
                          <v-chip size="x-small" variant="tonal" label color="success" class="font-weight-medium font-mono">
                            سهل: {{ bankAvailability?.byDifficulty?.easy ?? 0 }}
                          </v-chip>
                          <v-chip size="x-small" variant="tonal" label color="warning" class="font-weight-medium font-mono">
                            متوسط: {{ bankAvailability?.byDifficulty?.medium ?? 0 }}
                          </v-chip>
                          <v-chip size="x-small" variant="tonal" label color="error" class="font-weight-medium font-mono">
                            صعب: {{ bankAvailability?.byDifficulty?.hard ?? 0 }}
                          </v-chip>
                        </div>
                      </div>
                    </v-alert>
                  </div>

                  <!-- Section 2: Technical Details & Capacity -->
                  <div v-show="activeStep1Section === 2" class="section-group-card pa-6 rounded-2xl mb-6">
                    <div class="d-flex align-center gap-3 mb-5">
                      <v-avatar size="40" color="info" variant="tonal" class="rounded-xl">
                        <v-icon size="22">mdi-card-account-details-outline</v-icon>
                      </v-avatar>
                      <div>
                        <h4 class="text-subtitle-1 font-weight-black mb-0">2. تفاصيل وسعة ورقة الاختبار</h4>
                        <span class="text-caption text-medium-emphasis">تحديد عنوان ورقة الاختبار، رصيد الأسئلة، وإعدادات مكافحة التكرار</span>
                      </div>
                    </div>

                    <v-row dense class="mb-3">
                      <custom-text-field v-model="exam.title" cols="12" label="عنوان الاختبار الرسمي" icon="text" :max-length="255" :counter="255"
                        :rules="[rules.required, $max_length(255)]" />

                      <v-col cols="12" md="6">
                        <v-text-field
                          v-model.number="exam.questionsCount"
                          type="number"
                          label="عدد الأسئلة المطلوبة *"
                          variant="outlined"
                          density="compact"
                          rounded="lg"
                          hide-details="auto"
                          :min="5"
                          :max="effectiveMaxQuestions"
                          :hint="hasSelectedSubject && subjectTotalApproved > 0 ? `المتاح المعتمد في البنك لهذه المادة: ${subjectTotalApproved} سؤال` : ''"
                          persistent-hint
                          :rules="questionsCountRules"
                          prepend-inner-icon="mdi-counter"
                        />
                      </v-col>
                    </v-row>

                    <!-- Security Feature -->
                    <div class="pt-3 d-flex align-center justify-space-between flex-wrap gap-3">
                      <div class="d-flex align-center gap-3">
                        <v-avatar size="36" color="warning" variant="tonal" class="rounded-lg">
                          <v-icon size="20">mdi-shield-lock-outline</v-icon>
                        </v-avatar>
                        <div>
                          <div class="font-weight-bold text-subtitle-2">استبعاد الأسئلة المستخدمة سابقاً</div>
                          <div class="text-caption text-medium-emphasis">عدم إدراج الأسئلة التي تم استخدامها في اختبارات سابقة لنفس المقرر</div>
                        </div>
                      </div>
                      <v-switch v-model="exam.exclude_previously_used" color="warning" hide-details density="compact"
                        :label="exam.exclude_previously_used ? 'مفعل' : 'غير مفعل'" class="font-weight-bold ma-0" />
                    </div>
                  </div>

                  <!-- Section 3: Advanced Models Configuration -->
                  <div v-show="activeStep1Section === 3" class="section-group-card pa-6 rounded-2xl mb-6" style="overflow-x: hidden; min-width: 0;">
                    <div class="d-flex align-center gap-3 mb-5">
                      <v-avatar size="40" color="warning" variant="tonal" class="rounded-xl">
                        <v-icon size="22">mdi-file-multiple-outline</v-icon>
                      </v-avatar>
                      <div>
                        <h4 class="text-subtitle-1 font-weight-black mb-0">3. إعدادات النماذج التوليدية والتوزيع المناطقي</h4>
                        <span class="text-caption text-medium-emphasis">اختر نمط توليد النماذج: متطابقة وموحدة، أو متقدمة بمستويات صعوبة وتوزيع جغرافي</span>
                      </div>
                    </div>

                    <!-- Mode Comparison Cards Side-by-Side (متقابلة وواضحة) -->
                    <v-row dense class="mb-4">
                      <!-- Card 1: Uniform -->
                      <v-col cols="12" md="6">
                        <div
                          class="selection-card model-mode-card h-100 pa-4 rounded-xl cursor-pointer"
                          :class="{ 'is-active': modelsMode === 'uniform' }"
                          @click="setModelsMode('uniform')"
                        >
                          <div class="d-flex align-start gap-3">
                            <v-avatar size="40" :color="modelsMode === 'uniform' ? 'primary' : 'surface-variant'" :variant="modelsMode === 'uniform' ? 'flat' : 'tonal'" class="rounded-lg flex-shrink-0">
                              <v-icon size="20" :color="modelsMode === 'uniform' ? 'white' : 'medium-emphasis'">mdi-checkbox-multiple-marked-outline</v-icon>
                            </v-avatar>
                            <div class="flex-grow-1">
                              <div class="d-flex align-center justify-space-between mb-1">
                                <span class="font-weight-black text-subtitle-1">النمط الموحد (القياسي)</span>
                                <v-icon :color="modelsMode === 'uniform' ? 'primary' : 'medium-emphasis'" size="20">
                                  {{ modelsMode === 'uniform' ? 'mdi-radiobox-marked' : 'mdi-radiobox-blank' }}
                                </v-icon>
                              </div>
                              <p class="text-caption text-medium-emphasis mb-0 leading-relaxed">
                                توليد نماذج بنفس بنك الأسئلة المعتمد مع خلط وترتيب الأسئلة والخيارات آلياً لكل نموذج.
                              </p>
                            </div>
                          </div>
                        </div>
                      </v-col>

                      <!-- Card 2: Advanced -->
                      <v-col cols="12" md="6">
                        <div
                          class="selection-card model-mode-card h-100 pa-4 rounded-xl cursor-pointer"
                          :class="{ 'is-active is-active-warning': modelsMode === 'advanced' }"
                          @click="setModelsMode('advanced')"
                        >
                          <div class="d-flex align-start gap-3">
                            <v-avatar size="40" :color="modelsMode === 'advanced' ? 'warning' : 'surface-variant'" :variant="modelsMode === 'advanced' ? 'flat' : 'tonal'" class="rounded-lg flex-shrink-0">
                              <v-icon size="20" :color="modelsMode === 'advanced' ? 'white' : 'medium-emphasis'">mdi-layers-triple-outline</v-icon>
                            </v-avatar>
                            <div class="flex-grow-1">
                              <div class="d-flex align-center justify-space-between mb-1">
                                <span class="font-weight-black text-subtitle-1">النمط المتقدم والمناطقي</span>
                                <v-icon :color="modelsMode === 'advanced' ? 'warning' : 'medium-emphasis'" size="20">
                                  {{ modelsMode === 'advanced' ? 'mdi-radiobox-marked' : 'mdi-radiobox-blank' }}
                                </v-icon>
                              </div>
                              <p class="text-caption text-medium-emphasis mb-0 leading-relaxed">
                                توليد مجموعات نماذج متمايزة بنسب صعوبة متفاوتة، مع إمكانية ربطها بمناطق جغرافية محددة.
                              </p>
                            </div>
                          </div>
                        </div>
                      </v-col>
                    </v-row>

                    <!-- Uniform Mode: Models Count Configuration -->
                    <v-expand-transition>
                      <div v-if="modelsMode === 'uniform'" class="pt-2 mb-4">
                        <div class="d-flex align-center gap-3 mb-3">
                          <v-avatar size="36" color="primary" variant="tonal" class="rounded-lg">
                            <v-icon size="20">mdi-file-multiple</v-icon>
                          </v-avatar>
                          <div>
                            <span class="font-weight-bold text-subtitle-2">تحديد عدد النماذج المتطابقة للاختبار</span>
                            <div class="text-caption text-medium-emphasis">سيتم توليد عدد النماذج المحددة بنفس بنك الأسئلة المعتمد وترتيب مختلف للأسئلة والخيارات (نموذج A, B, C...)</div>
                          </div>
                        </div>

                        <v-row dense class="align-center">
                          <v-col cols="12" md="6">
                            <v-text-field
                              v-model.number="exam.modelsCount"
                              type="number"
                              label="عدد النماذج المنسخة *"
                              variant="outlined"
                              density="compact"
                              rounded="lg"
                              hide-details="auto"
                              :min="1"
                              :max="10"
                              :rules="modelsMode === 'uniform' ? [v => (!!v && Number(v) >= 1 && Number(v) <= 10) || 'مطلوب (بين 1 و 10 نماذج)'] : []"
                              prepend-inner-icon="mdi-file-multiple"
                            />
                          </v-col>
                        </v-row>
                      </div>
                    </v-expand-transition>

                    <v-expand-transition>
                      <div v-if="modelsMode === 'advanced'">
                        <!-- Model Groups Cards with Distinct Borders & Visual Separation -->
                        <template v-for="(group, gIdx) in modelGroups" :key="gIdx">
                          <div class="pa-5 pa-md-6 rounded-2xl model-group-card">
                            <!-- Distinctive Group Header Banner -->
                            <div class="model-group-header-banner d-flex align-center justify-space-between mb-5 pa-3.5 px-4 rounded-xl flex-wrap gap-3">
                              <div class="d-flex align-center gap-3 flex-wrap">
                                <div class="d-flex align-center gap-2.5">
                                  <v-avatar
                                    size="38"
                                    color="primary"
                                    variant="flat"
                                    class="rounded-xl font-weight-black text-subtitle-2 text-white shadow-sm"
                                  >
                                    {{ gIdx + 1 }}
                                  </v-avatar>
                                  <div>
                                    <div class="d-flex align-center gap-2">
                                      <span class="font-weight-black text-subtitle-1 text-high-emphasis">{{ group.name || ('المجموعة ' + (gIdx + 1)) }}</span>
                                      <v-chip size="small" color="primary" variant="tonal" label class="font-weight-medium">
                                        {{ group.count }} {{ group.count === 1 ? 'نموذج' : group.count === 2 ? 'نموذجان' : 'نماذج' }}
                                      </v-chip>
                                    </div>
                                    <span class="text-caption text-medium-emphasis">إعدادات النماذج والخصائص المخصصة لهذه المجموعة</span>
                                  </div>
                                </div>
                              </div>

                              <div class="d-flex align-center gap-2 flex-wrap">
                                <v-chip size="small" :color="difficultyColor(group.difficulty_profile)" variant="tonal" label class="font-weight-medium">
                                  <v-icon start size="14">mdi-speedometer</v-icon>
                                  {{ difficultyLabel(group.difficulty_profile) }}
                                </v-chip>
                                <v-chip
                                  size="small"
                                  :color="(group.questions_variation || 'same_scrambled') === 'different_questions' ? 'secondary' : 'primary'"
                                  variant="tonal"
                                  label
                                  class="font-weight-medium"
                                >
                                  <v-icon start size="14">
                                    {{ (group.questions_variation || 'same_scrambled') === 'different_questions' ? 'mdi-layers-triple' : 'mdi-shuffle-variant' }}
                                  </v-icon>
                                  {{ (group.questions_variation || 'same_scrambled') === 'different_questions' ? 'أسئلة مستقلة' : 'خلط وترتيب' }}
                                </v-chip>
                                <custom-btn
                                  type="show"
                                  label="حذف المجموعة"
                                  icon="mdi-trash-can-outline"
                                  color="error"
                                  variant="tonal"
                                  v-if="modelGroups.length > 1"
                                  class="rounded-lg font-weight-bold px-3 ms-md-2"
                                  :click="() => { removeModelGroup(gIdx) }"
                                />
                              </div>
                            </div>

                          <v-row dense class="mb-4 align-center">
                            <v-col cols="12" md="4">
                              <v-text-field
                                v-model="group.name"
                                label="اسم / مسمى المجموعة" :maxlength="100" :counter="100" :rules="[$max_length(100)]"
                                :placeholder="'المجموعة ' + (gIdx + 1)"
                                variant="outlined"
                                density="compact"
                                rounded="lg"
                                hide-details="auto"
                                prepend-inner-icon="mdi-tag-outline"
                              />
                            </v-col>
                            <v-col cols="12" md="4">
                              <v-text-field
                                v-model.number="group.count"
                                type="number"
                                label="عدد النماذج في هذه المجموعة *"
                                variant="outlined"
                                density="compact"
                                rounded="lg"
                                hide-details="auto"
                                :min="1"
                                :max="10"
                                :rules="[v => (!!v && Number(v) >= 1 && Number(v) <= 10) || 'مطلوب (1-10 نماذج)']"
                                prepend-inner-icon="mdi-file-multiple"
                              />
                            </v-col>
                            <auto-list
                              v-model="group.difficulty_profile"
                              name="LocalLabelOption"
                              :objects="difficultyProfiles"
                              label="ملف الصعوبة المعتمد"
                              icon="speedometer"
                              cols="4"
                              :add="false"
                              :clearable="false"
                              :hideDetails="'auto'"
                              @update:model-value="applyDifficultyPreset(group)"
                            />
                          </v-row>

                          <!-- Question Variation Mode for this Group -->
                          <div class="pa-4 rounded-xl mb-4 group-inner-section group-variation-container">
                            <div class="d-flex align-center justify-space-between mb-3 flex-wrap gap-2">
                              <span class="text-caption font-weight-black text-primary d-flex align-center">
                                <v-icon size="16" color="primary" class="me-1">mdi-swap-horizontal-bold</v-icon>
                                تنوع الأسئلة داخل نماذج {{ group.name || ('المجموعة ' + (gIdx + 1)) }}:
                              </span>
                              <v-chip
                                size="x-small"
                                :color="(group.questions_variation || 'same_scrambled') === 'different_questions' ? 'secondary' : 'primary'"
                                variant="tonal"
                                label
                                class="font-weight-medium"
                              >
                                {{ (group.questions_variation || 'same_scrambled') === 'different_questions' ? 'أسئلة مستقلة لكل نموذج' : 'نفس الأسئلة (خلط وترتيب)' }}
                              </v-chip>
                            </div>

                            <v-row dense>
                              <v-col cols="12" sm="6">
                                <div
                                  class="selection-card h-100 pa-3 rounded-lg cursor-pointer transition-swing"
                                  :class="{ 'is-active': (group.questions_variation || 'same_scrambled') === 'same_scrambled' }"
                                  @click="group.questions_variation = 'same_scrambled'"
                                >
                                  <div class="d-flex align-start gap-2.5">
                                    <v-avatar
                                      size="32"
                                      :color="(group.questions_variation || 'same_scrambled') === 'same_scrambled' ? 'primary' : 'surface-variant'"
                                      :variant="(group.questions_variation || 'same_scrambled') === 'same_scrambled' ? 'flat' : 'tonal'"
                                      class="rounded-lg flex-shrink-0"
                                    >
                                      <v-icon size="18" :color="(group.questions_variation || 'same_scrambled') === 'same_scrambled' ? 'white' : 'medium-emphasis'">
                                        mdi-shuffle-variant
                                      </v-icon>
                                    </v-avatar>
                                    <div class="flex-grow-1">
                                      <div class="d-flex align-center justify-space-between mb-1">
                                        <span class="font-weight-bold text-caption text-high-emphasis">نفس الأسئلة والخيارات بترتيب مختلف</span>
                                        <v-icon
                                          :color="(group.questions_variation || 'same_scrambled') === 'same_scrambled' ? 'primary' : 'medium-emphasis'"
                                          size="16"
                                        >
                                          {{ (group.questions_variation || 'same_scrambled') === 'same_scrambled' ? 'mdi-radiobox-marked' : 'mdi-radiobox-blank' }}
                                        </v-icon>
                                      </div>
                                      <p class="text-caption text-medium-emphasis mb-0" style="font-size: 11px !important; line-height: 1.4;">
                                        نماذج المجموعة تتشارك نفس حزمة الأسئلة مع إعادة ترتيب مواقع الأسئلة وخيارات الإجابة منعاً للغش.
                                      </p>
                                    </div>
                                  </div>
                                </div>
                              </v-col>

                              <v-col cols="12" sm="6">
                                <div
                                  class="selection-card h-100 pa-3 rounded-lg cursor-pointer transition-swing"
                                  :class="{ 'is-active': group.questions_variation === 'different_questions' }"
                                  @click="group.questions_variation = 'different_questions'"
                                >
                                  <div class="d-flex align-start gap-2.5">
                                    <v-avatar
                                      size="32"
                                      :color="group.questions_variation === 'different_questions' ? 'secondary' : 'surface-variant'"
                                      :variant="group.questions_variation === 'different_questions' ? 'flat' : 'tonal'"
                                      class="rounded-lg flex-shrink-0"
                                    >
                                      <v-icon size="18" :color="group.questions_variation === 'different_questions' ? 'white' : 'medium-emphasis'">
                                        mdi-layers-triple
                                      </v-icon>
                                    </v-avatar>
                                    <div class="flex-grow-1">
                                      <div class="d-flex align-center justify-space-between mb-1">
                                        <span class="font-weight-bold text-caption text-high-emphasis">أسئلة مختلفة ومستقلة في كل نموذج</span>
                                        <v-icon
                                          :color="group.questions_variation === 'different_questions' ? 'secondary' : 'medium-emphasis'"
                                          size="16"
                                        >
                                          {{ group.questions_variation === 'different_questions' ? 'mdi-radiobox-marked' : 'mdi-radiobox-blank' }}
                                        </v-icon>
                                      </div>
                                      <p class="text-caption text-medium-emphasis mb-0" style="font-size: 11px !important; line-height: 1.4;">
                                        توليد حزمة أسئلة مختلفة ومستقلة تماماً لكل نموذج من بنك الأسئلة وفق معايير المجموعة.
                                      </p>
                                    </div>
                                  </div>
                                </div>
                              </v-col>
                            </v-row>
                          </div>

                          <!-- Difficulty Distribution Sliders -->
                          <div class="pa-4 rounded-xl mb-4 group-inner-section group-difficulty-container">
                            <div class="d-flex align-center justify-space-between mb-3 flex-wrap gap-2">
                              <span class="text-caption font-weight-bold text-medium-emphasis d-flex align-center">
                                <v-icon size="16" class="me-1">mdi-speedometer</v-icon>
                                توزيع أوزان الصعوبة لـ {{ group.name || ('المجموعة ' + (gIdx + 1)) }}:
                              </span>
                              <div class="d-flex align-center gap-2">
                                <v-chip
                                  size="small"
                                  :color="groupDiffTotal(group) === 100 ? 'success' : 'warning'"
                                  variant="tonal"
                                  label
                                  class="font-weight-medium"
                                >
                                  الإجمالي: {{ groupDiffTotal(group) }}% / 100%
                                </v-chip>
                              </div>
                            </div>

                            <v-row dense>
                              <v-col v-for="diff in difficultyItems" :key="diff.key" cols="12" md="4">
                                <div class="pa-3 rounded-lg border-subtle h-100 d-flex flex-column justify-space-between">
                                  <div class="d-flex align-center justify-space-between mb-2">
                                    <span class="text-caption font-weight-bold">{{ diff.label }}</span>
                                    <v-chip size="x-small" :color="diff.color" variant="tonal" label class="font-weight-medium">
                                      {{ Math.round(group.difficulty_distribution[diff.key] || 0) }}%
                                    </v-chip>
                                  </div>

                                  <div class="d-flex align-center gap-2">
                                    <v-btn
                                      icon="mdi-minus"
                                      size="x-small"
                                      :color="diff.color"
                                      variant="tonal"
                                      title="إنقاص نسبة الصعوبة 5%"
                                      aria-label="إنقاص نسبة الصعوبة 5%"
                                      :disabled="(group.difficulty_distribution[diff.key] || 0) <= 0"
                                      @click="stepGroupDiff(group, diff.key, -5)"
                                    />

                                    <v-slider
                                      :model-value="group.difficulty_distribution[diff.key]"
                                      :min="0"
                                      :max="100"
                                      :step="5"
                                      :color="diff.color"
                                      hide-details
                                      thumb-size="14"
                                      track-size="6"
                                      class="flex-grow-1"
                                      @update:model-value="(val) => updateGroupDiff(group, diff.key, val)"
                                    />

                                    <v-btn
                                      icon="mdi-plus"
                                      size="x-small"
                                      :color="diff.color"
                                      variant="tonal"
                                      title="زيادة نسبة الصعوبة 5%"
                                      aria-label="زيادة نسبة الصعوبة 5%"
                                      :disabled="groupDiffTotal(group) >= 100"
                                      @click="stepGroupDiff(group, diff.key, 5)"
                                    />
                                  </div>
                                </div>
                              </v-col>
                            </v-row>

                            <v-alert v-if="groupDiffTotal(group) !== 100" type="warning" density="compact" variant="tonal" class="mt-3 rounded-lg">
                              إجمالي نسب الصعوبة: {{ groupDiffTotal(group) }}% (المتبقي: {{ 100 - groupDiffTotal(group) }}% يجب توزيعه للوصول إلى 100%)
                            </v-alert>
                          </div>

                          <!-- Geographic Target Scope for this Model Group -->
                          <div class="pa-4 rounded-xl mb-2 group-inner-section group-geo-container">
                            <div class="d-flex align-center justify-space-between mb-3 flex-wrap gap-2">
                              <span class="text-caption font-weight-bold text-medium-emphasis d-flex align-center">
                                <v-icon size="16" class="me-1" color="secondary">mdi-map-marker-radius</v-icon>
                                النطاق والمناطق المستهدفة حصرياً لـ {{ group.name || ('المجموعة ' + (gIdx + 1)) }}:
                              </span>
                              <v-chip v-if="(group.scope_level || 'all') !== 'all' && group.target_ids?.length" size="x-small" color="secondary" variant="tonal" label class="font-weight-medium">
                                تم تحديد {{ group.target_ids.length }} منطقة
                              </v-chip>
                            </div>

                            <!-- Scope Level Toggle -->
                            <v-btn-toggle
                              v-model="group.scope_level"
                              mandatory
                              color="deep-purple"
                              variant="outlined"
                              density="compact"
                              rounded="lg"
                              class="mb-3 d-flex flex-wrap"
                              @update:model-value="onGroupScopeLevelChange(group)"
                            >
                              <v-btn value="all" size="small" class="flex-grow-1 font-weight-bold" prepend-icon="mdi-earth">
                                كافة المناطق (عام)
                              </v-btn>
                              <v-btn value="governorate" size="small" class="flex-grow-1 font-weight-bold" prepend-icon="mdi-city-variant-outline">
                                محافظات محددة
                              </v-btn>
                              <v-btn v-if="exam.institution_type === 'school'" value="directorate" size="small" class="flex-grow-1 font-weight-bold" prepend-icon="mdi-map-marker-radius">
                                مديريات محددة
                              </v-btn>
                              <v-btn value="school" size="small" class="flex-grow-1 font-weight-bold" prepend-icon="mdi-school-outline">
                                {{ exam.institution_type === 'university' ? 'جامعات محددة' : exam.institution_type === 'institute' ? 'معاهد محددة' : 'مدارس محددة' }}
                              </v-btn>
                            </v-btn-toggle>

                            <!-- Level 1: All regions -->
                            <div v-if="(group.scope_level || 'all') === 'all'" class="d-flex align-center gap-2 py-1 text-medium-emphasis text-caption">
                              <v-icon size="16" color="success">mdi-check-circle-outline</v-icon>
                              <span>تسري هذه المجموعة على جميع المناطق دون حصر جغرافي.</span>
                            </div>

                            <!-- Level 2: Specific Governorates -->
                            <div v-else-if="group.scope_level === 'governorate'">
                              <v-row dense>
                                <auto-list
                                  v-model="group.target_ids"
                                  name="LocalNameArOption"
                                  :objects="governoratesList"
                                  label="المحافظات المستهدفة لهذه المجموعة *"
                                  icon="city-variant-outline"
                                  cols="12"
                                  :multiple="true"
                                  :maxChips="3"
                                  :add="false"
                                  :hideDetails="'auto'"
                                  :rules="[v => (Array.isArray(v) && v.length > 0) || 'يرجى تحديد محافظة واحدة على الأقل لهذه المجموعة']"
                                />
                              </v-row>
                            </div>

                            <!-- Level 3: Specific Directorates -->
                            <div v-else-if="group.scope_level === 'directorate'">
                              <v-row dense>
                                <auto-list
                                  v-model="group.filter_governorate_id"
                                  name="LocalNameArOption"
                                  :objects="governoratesList"
                                  label="تصفية بالمحافظة (اختياري)"
                                  icon="filter-variant"
                                  cols="4"
                                  :add="false"
                                  :hideDetails="'auto'"
                                />
                                <auto-list
                                  v-model="group.target_ids"
                                  name="LocalNameArOption"
                                  :objects="getDirectoratesForGroup(group)"
                                  label="المديريات المستهدفة لهذه المجموعة *"
                                  icon="map-marker-radius"
                                  cols="8"
                                  :multiple="true"
                                  :maxChips="3"
                                  :add="false"
                                  :hideDetails="'auto'"
                                  :rules="[v => (Array.isArray(v) && v.length > 0) || 'يرجى تحديد مديرية واحدة على الأقل']"
                                />
                              </v-row>
                            </div>

                            <!-- Level 4: Specific Schools / Institutions -->
                            <div v-else-if="group.scope_level === 'school'">
                              <v-row dense>
                                <auto-list
                                  v-model="group.filter_governorate_id"
                                  name="LocalNameArOption"
                                  :objects="governoratesList"
                                  label="المحافظة *"
                                  icon="city-variant-outline"
                                  :cols="exam.institution_type === 'school' ? '3' : '4'"
                                  :add="false"
                                  :rules="[$required]"
                                  :hideDetails="'auto'"
                                  @update:model-value="onGroupFilterGovForSchool(group)"
                                />
                                <auto-list
                                  v-if="exam.institution_type === 'school'"
                                  v-model="group.filter_directorate_id"
                                  name="LocalNameArOption"
                                  :objects="getDirectoratesForFilterGov(group.filter_governorate_id)"
                                  label="المديرية *"
                                  icon="map-marker-radius"
                                  cols="3"
                                  :add="false"
                                  :rules="[$required]"
                                  :disabled="!group.filter_governorate_id"
                                  :hideDetails="'auto'"
                                  @update:model-value="onGroupFilterDirForSchool(group)"
                                />
                                <auto-list
                                  v-model="group.target_ids"
                                  name="LocalNameArOption"
                                  :objects="group.availableSchools || []"
                                  :label="exam.institution_type === 'university' ? 'الجامعات / الكليات المستهدفة *' : exam.institution_type === 'institute' ? 'المعاهد المستهدفة *' : 'المدارس المستهدفة *'"
                                  :icon="exam.institution_type === 'university' ? 'domain' : 'school'"
                                  :cols="exam.institution_type === 'school' ? '6' : '8'"
                                  :multiple="true"
                                  :maxChips="3"
                                  :add="false"
                                  :disabled="isGroupSchoolDisabled(group)"
                                  :hideDetails="'auto'"
                                  :rules="[v => (Array.isArray(v) && v.length > 0) || 'يرجى تحديد مؤسسة واحدة على الأقل']"
                                />
                              </v-row>
                            </div>
                          </div>
                        </div>

                        <!-- Distinctive Visual Divider between consecutive groups -->
                        <div v-if="gIdx < modelGroups.length - 1" class="d-flex align-center justify-center my-6">
                          <div class="group-divider-line flex-grow-1"></div>
                          <div class="group-divider-badge d-flex align-center gap-1.5 px-4 py-1.5 rounded-lg mx-3 text-caption font-weight-medium">
                            <v-icon size="16" color="primary">mdi-arrow-down-bold-circle-outline</v-icon>
                            <span>المجموعة التالية ({{ gIdx + 2 }})</span>
                          </div>
                          <div class="group-divider-line flex-grow-1"></div>
                        </div>
                      </template>

                        <div class="d-flex align-center justify-space-between mt-4 flex-wrap gap-2">
                          <custom-btn type="add" label="إضافة مجموعة نماذج جديدة" icon="mdi-plus" variant="tonal" color="primary"
                            class="font-weight-bold" :click="addModelGroup" />
                          <v-chip size="small" color="info" variant="tonal" label class="font-weight-medium">
                            إجمالي عدد النماذج: {{ totalModelsCount }}
                          </v-chip>
                        </div>
                      </div>
                    </v-expand-transition>
                  </div>
                </v-col>
              </v-row>
            </v-form>

</template>

<script setup>
import { ref, computed } from 'vue'
import { rules } from '@/utils/validations'
import { difficultyColor, difficultyLabel } from '../../composables/examHelpers'

const step1Form = ref(null)

const props = defineProps({
  exam: {
    type: Object,
    required: true
  },
  activeStep1Section: {
    type: Number,
    default: 1
  },
  validatedOnce: {
    type: Boolean,
    default: false
  },
  invalidSectionsCount: {
    type: Number,
    default: 0
  },
  isSectionValid: {
    type: Function,
    required: true
  },
  step1NavItems: {
    type: Array,
    required: true
  },
  isLoadingForEdit: {
    type: Boolean,
    default: false
  },
  requiredRule: {
    type: [Array, Function],
    default: () => [v => !!v || 'هذا الحقل مطلوب']
  },
  modelsMode: {
    type: String,
    default: 'uniform'
  },
  totalModelsCount: {
    type: Number,
    default: 1
  },
  modelGroups: {
    type: Array,
    default: () => []
  },
  difficultyItems: {
    type: Array,
    default: () => []
  },
  difficultyProfiles: {
    type: Array,
    default: () => []
  },
  governoratesList: {
    type: Array,
    default: () => []
  },
  loadingGeoData: {
    type: Boolean,
    default: false
  },
  loadingSchools: {
    type: Boolean,
    default: false
  },
  onInstitutionTypeToggle: {
    type: Function,
    required: true
  },
  setModelsMode: {
    type: Function,
    required: true
  },
  setModelsCount: {
    type: Function,
    required: true
  },
  addModelGroup: {
    type: Function,
    required: true
  },
  removeModelGroup: {
    type: Function,
    required: true
  },
  applyDifficultyPreset: {
    type: Function,
    required: true
  },
  updateGroupDiff: {
    type: Function,
    required: true
  },
  stepGroupDiff: {
    type: Function,
    required: true
  },
  groupDiffTotal: {
    type: Function,
    required: true
  },
  onGroupScopeLevelChange: {
    type: Function,
    required: true
  },
  onGroupFilterGovForSchool: {
    type: Function,
    required: true
  },
  onGroupFilterDirForSchool: {
    type: Function,
    required: true
  },
  getDirectoratesForGroup: {
    type: Function,
    required: true
  },
  getDirectoratesForFilterGov: {
    type: Function,
    required: true
  },
  isGroupSchoolDisabled: {
    type: Function,
    required: true
  },
  bankAvailability: {
    type: Object,
    default: null
  },
  availabilityLoading: {
    type: Boolean,
    default: false
  },
  subjectUnitsCount: {
    type: Number,
    default: 0
  }
})

const hasSelectedSubject = computed(() => Boolean(
  (props.exam.institution_type === 'school' && props.exam.subjectId)
  || (props.exam.institution_type === 'university' && props.exam.semesterSubjectId)
  || (props.exam.institution_type === 'institute' && props.exam.instituteSubjectId)
))

const subjectTotalApproved = computed(() => Number(props.bankAvailability?.totalApproved) || 0)
const effectiveMaxQuestions = computed(() => {
  if (hasSelectedSubject.value && !props.availabilityLoading && props.bankAvailability !== null && subjectTotalApproved.value > 0) {
    return Math.min(100, subjectTotalApproved.value)
  }
  return 100
})
const questionsCountRules = computed(() => [
  (v) => (!!v && Number(v) >= 5) || 'مطلوب (الحد الأدنى 5 أسئلة)',
  (v) => {
    const n = Number(v)
    if (!Number.isFinite(n)) return 'أدخل رقماً صحيحاً'
    if (n > 100) return 'الحد الأقصى للورقة الواحدة هو 100 سؤال'
    if (hasSelectedSubject.value && !props.availabilityLoading && props.bankAvailability !== null) {
      if (subjectTotalApproved.value === 0) return 'لا توجد أسئلة معتمدة لهذه المادة حالياً'
      if (n > subjectTotalApproved.value) {
        return `الحد الأقصى المتاح في بنك الأسئلة لهذه المادة هو ${subjectTotalApproved.value} سؤالاً`
      }
    }
    return true
  },
])

const subjectStatusType = computed(() => {
  if (props.availabilityLoading) return 'info'
  if (props.subjectUnitsCount === 0 || subjectTotalApproved.value === 0) return 'warning'
  if (Number(props.exam.questionsCount) > subjectTotalApproved.value) return 'warning'
  return 'success'
})

defineEmits(['update:activeStep1Section'])

defineExpose({
  validate: () => step1Form.value?.validate(),
  step1Form
})
</script>
