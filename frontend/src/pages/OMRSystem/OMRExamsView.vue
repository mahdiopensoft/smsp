<template>
  <div class="qb-omr-exams-linking-v4 pa-4 pa-md-6">

    <!-- Unified Filter Fields (Standard Tripartite Institution Filters matching students-master) -->
    <filter-fields label="خيارات التصفية والبحث المتقدم في الاختبارات" class="main-card border-0 pa-5 rounded-2xl mb-6 elevation-1">
      <v-row dense class="align-center">
        <!-- 1. نوع المؤسسة التعليمية (حقل واحد قياسي موحد بنمط students-master) -->
        <v-col cols="12" sm="6" md="3">
          <auto-list
            v-model="filterInstitutionType"
            name="InstitutionType"
            placeholder="نوع المؤسسة التعليمية"
            label="نوع المؤسسة التعليمية"
            cols="12"
            :add="false"
            @update:model-value="onInstitutionTypeChange"
          />
        </v-col>

        <!-- 2. المحافظة -->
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

        <!-- 3. المديرية (تظهر للمدارس) -->
        <v-col v-if="isSchoolFilter" cols="12" sm="6" md="3">
          <auto-list
            v-model="filterDirectorate"
            name="Directorate"
            :param="filterGovernorate"
            :placeholder="filterGovernorate ? 'المديرية' : 'اختر المحافظة أولاً'"
            label="المديرية"
            cols="12"
            :add="false"
            :disabled="!filterGovernorate"
            @update:model-value="onDirectorateChange"
          />
        </v-col>

        <!-- 4. المركز الامتحاني (مدارس/الكل) أو المؤسسة (جامعات/معاهد) -->
        <v-col cols="12" sm="6" md="3">
          <auto-list v-if="isSchoolFilter" v-model="filterExamCenter" name="ExamCenter" :param="centerFilterParam" :placeholder="filterDirectorate ? 'المركز الامتحاني' : (filterGovernorate ? 'المركز الامتحاني (المحافظة)' : 'المركز الامتحاني')" label="المركز الامتحاني" cols="12" :add="false" />
          <auto-list v-else v-model="filterOrganization" name="Organization" :param="orgParam" :placeholder="orgPlaceholder" :label="orgFieldLabel" cols="12" :add="false" :disabled="isOrgDisabled" />
        </v-col>

        <!-- 🏫 School Filters (المرحلة، الصف والمسار، المادة) -->
        <template v-if="filterInstitutionType === 'school'">
          <v-col cols="12" sm="6" md="3">
            <auto-list
              v-model="filterStage"
              name="Stage"
              label="المرحلة الدراسية"
              placeholder="المرحلة الدراسية"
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
              label="الصف والمسار المدرسي"
              placeholder="الصف والمسار المدرسي"
              cols="12"
              :add="false"
              :disabled="!filterStage"
              @update:model-value="onClassTrackChange"
            />
          </v-col>
          <v-col cols="12" sm="6" md="3">
            <auto-list
              v-model="filterSubject"
              name="Subject"
              :param="subjectFilterParam"
              label="المادة الدراسية"
              :placeholder="filterClassTrack ? 'المادة الدراسية' : 'اختر الصف والمسار أولاً'"
              cols="12"
              :add="false"
              :disabled="!filterClassTrack"
            />
          </v-col>
        </template>

        <!-- 🎓 University Filters (الكلية، القسم، التخصص، المقرر) -->
        <template v-if="filterInstitutionType === 'university'">
          <v-col cols="12" sm="6" md="3">
            <auto-list
              v-model="filterCollege"
              name="College"
              label="الكلية الجامعية"
              placeholder="الكلية الجامعية"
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
              label="القسم الأكاديمي"
              placeholder="القسم الأكاديمي"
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
              :param="filterDepartment"
              label="التخصص والبرنامج"
              placeholder="التخصص والبرنامج"
              cols="12"
              :add="false"
              :disabled="!filterDepartment"
              @update:model-value="onSpecializationChange"
            />
          </v-col>
          <v-col cols="12" sm="6" md="3">
            <auto-list v-model="filterSemesterSubject" name="SemesterSubject" :param="filterSpecialization" label="مقرر الفصل الجامعي" :placeholder="filterSpecialization ? 'مقرر الفصل الجامعي' : 'اختر التخصص أولاً'" cols="12" :add="false" :disabled="!filterSpecialization" />
          </v-col>
        </template>

        <!-- 🏢 Institute Filters (المجال المهني، نظام التعليم، التخصص، المادة) -->
        <template v-if="filterInstitutionType === 'institute'">
          <v-col cols="12" sm="6" md="3">
            <auto-list
              v-model="filterInstituteField"
              name="InstituteField"
              label="المجال المهني / التقني"
              placeholder="المجال المهني / التقني"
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
              label="نظام التعليم والتدريب"
              placeholder="نظام التعليم والتدريب"
              cols="12"
              :add="false"
              :disabled="!filterInstituteField"
              @update:model-value="onInstituteEducationSystemChange"
            />
          </v-col>
          <v-col cols="12" sm="6" md="3">
            <auto-list
              v-model="filterInstituteSpecialization"
              name="InstituteSpecialization"
              :param="instituteSpecParam"
              label="التخصص المهني"
              placeholder="التخصص المهني"
              cols="12"
              :add="false"
              :disabled="!filterInstituteEducationSystem"
            />
          </v-col>
          <v-col cols="12" sm="6" md="3">
            <auto-list v-model="filterInstituteSubject" name="InstituteSubject" :param="instituteSubjectParam" label="المادة الدراسية للمعهد" :placeholder="filterInstituteSpecialization ? 'المادة الدراسية للمعهد' : 'اختر التخصص المهني أولاً'" cols="12" :add="false" :disabled="!filterInstituteSpecialization" />
          </v-col>
        </template>

        <!-- Fallback Subject if All / None selected -->
        <v-col v-if="!filterInstitutionType || filterInstitutionType === 'all'" cols="12" sm="6" md="3">
          <auto-list
            v-model="filterSubject"
            name="Subject"
            placeholder="المادة الدراسية (عام)"
            label="المادة الدراسية (عام)"
            cols="12"
            :add="false"
          />
        </v-col>

        <!-- Actions -->
        <v-col cols="auto" class="d-flex align-center gap-2 mb-6">
          <custom-btn
            type="filter"
            label="فلترة"
            color="primary"
            class="font-weight-bold px-5"
            :click="fetchExams"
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

    <!-- Unified Custom Data Table -->
    <div class="main-card rounded-2xl mb-6 overflow-x-auto">
      <custom-data-table
        v-bind="{
          items: examsTableItems,
          getData: getExamsData,
          headers,
          loading,
          actionList: examActionList,
        }"
        :hasFilter="false"
        :log="false"
        :restore="false"
      >
        <template v-slot:item-slot="{ item, key }">
          <!-- Exam Title (without code) -->
          <template v-if="key === 'exam_info'">
            <div
              class="py-2 cursor-pointer exam-row-title-trigger"
              @click.stop="openExamHub(item)"
              title="انقر لفتح كشوفات الطلاب والأسئلة ومفاتيح الحل وتوليد الأوراق"
            >
              <div class="font-weight-bold text-body-2 text-on-surface exam-clickable-title text-truncate" style="max-width: 240px;" :title="item.title">{{ item.title }}</div>
              <div v-if="item.created_at" class="text-caption text-medium-emphasis mt-1">
                <span>{{ item.created_at }}</span>
              </div>
              <!-- شارة حالة أمر الطباعة إذا تم اعتماده أو إرجاعه -->
              <div v-if="getExamPrintOrder(item)" class="mt-1">
                <v-tooltip v-if="getExamPrintOrder(item).status === 'failed' || getExamPrintOrder(item).status === 'returned'" location="bottom">
                  <template #activator="{ props: tProps }">
                    <v-chip v-bind="tProps" size="x-small" color="error" variant="tonal" class="font-weight-bold">
                      مرتجع: {{ getExamPrintOrder(item).return_reason || 'يحتاج تعديل' }}
                    </v-chip>
                  </template>
                  <span>سبب الإرجاع: {{ getExamPrintOrder(item).return_reason }}</span>
                </v-tooltip>

                <v-chip v-else-if="getExamPrintOrder(item).status === 'completed'" size="x-small" color="success" variant="tonal" class="font-weight-bold">
                  مكتمل الطباعة 100%
                </v-chip>

                <v-chip v-else-if="getExamPrintOrder(item).status === 'scheduled'" size="x-small" color="info" variant="tonal" class="font-weight-bold">
                  مجدول: {{ getExamPrintOrder(item).scheduled_print_date }}
                </v-chip>

                <v-chip v-else-if="getExamPrintOrder(item).status === 'ready' || getExamPrintOrder(item).status === 'printing'" size="x-small" color="teal" variant="tonal" class="font-weight-bold">
                  جاهز للتنفيذ بالمستحقة
                </v-chip>

                <v-chip v-else-if="getExamPrintOrder(item).status === 'pending'" size="x-small" color="amber-darken-3" variant="tonal" class="font-weight-bold">
                  طلب قيد الاعتماد: {{ getExamPrintOrder(item).order_number }}
                </v-chip>
              </div>
            </div>
          </template>

          <!-- Subject Only (without year) -->
          <template v-else-if="key === 'subject_info'">
            <div class="font-weight-bold text-body-2 text-primary text-truncate" style="max-width: 140px;" :title="item.subject_name">
              {{ item.subject_name || '—' }}
            </div>
          </template>

          <!-- 1. المحافظة -->
          <template v-else-if="key === 'governorate'">
            <div class="text-center">
              <v-tooltip v-if="item.governorates_count > 1" location="top">
                <template #activator="{ props: tProps }">
                  <span v-bind="tProps" class="text-body-2 font-weight-medium cursor-pointer">
                    {{ activeDisplayGovernorate(item) }}
                    <span class="text-caption text-primary font-weight-bold">(+{{ item.governorates_count - 1 }})</span>
                  </span>
                </template>
                <span>المحافظات المشمولة: {{ item.governorates_list.join('، ') }}</span>
              </v-tooltip>
              <span v-else class="text-body-2 font-weight-medium">{{ activeDisplayGovernorate(item) }}</span>
            </div>
          </template>

          <!-- 2. المديرية -->
          <template v-else-if="key === 'directorate'">
            <div class="text-center">
              <v-tooltip v-if="item.directorates_count > 1" location="top">
                <template #activator="{ props: tProps }">
                  <span v-bind="tProps" class="text-body-2 font-weight-medium cursor-pointer">
                    {{ activeDisplayDirectorate(item) }}
                    <span class="text-caption text-primary font-weight-bold">(+{{ item.directorates_count - 1 }})</span>
                  </span>
                </template>
                <span>المديريات المشمولة: {{ item.directorates_list.join('، ') }}</span>
              </v-tooltip>
              <span v-else class="text-body-2 font-weight-medium">{{ activeDisplayDirectorate(item) }}</span>
            </div>
          </template>

          <!-- 3. المركز الامتحاني / المدرسة -->
          <template v-else-if="key === 'school_center'">
            <div class="py-1">
              <div class="d-flex align-center gap-1.5">
                <span class="font-weight-bold text-body-2 text-truncate" style="max-width: 185px;" :title="item.school_center">
                  {{ item.school_center }}
                </span>
                <v-tooltip v-if="item.schools_count > 1 || (item.all_schools_count && item.all_schools_count > 1)" location="top">
                  <template #activator="{ props: tProps }">
                    <span v-bind="tProps" class="text-caption text-primary font-weight-bold cursor-pointer">
                      (+{{ (item.schools_count > 1 ? item.schools_count : item.all_schools_count) - 1 }})
                    </span>
                  </template>
                  <div>
                    <div v-if="item.schools_list && item.schools_list.length > 1" class="font-weight-bold mb-1">
                      المراكز في النطاق المحدد: {{ item.schools_list.join('، ') }}
                    </div>
                    <div class="text-caption">
                      إجمالي كافة المراكز المقيدة للاختبار: {{ (item.all_schools_list || item.schools_list || []).join('، ') }}
                    </div>
                  </div>
                </v-tooltip>
              </div>
              <div class="text-caption text-medium-emphasis mt-0.5">
                <span v-if="item.all_schools_count && item.all_schools_count > item.schools_count">
                  مركز بالمديرية (إجمالي: {{ item.all_schools_count }} مراكز)
                </span>
                <span v-else-if="item.schools_count > 1">
                  إجمالي: {{ item.schools_count }} مراكز امتحانية
                </span>
                <span v-else>
                  مركز امتحاني معتمد
                </span>
              </div>
            </div>
          </template>

          <!-- Versions & Questions (Compact — never stretches wide even with 30+ models) -->
          <template v-else-if="key === 'versions_info'">
            <div
              class="cursor-pointer py-1 text-center mx-auto"
              style="max-width: 150px;"
              @click.stop="openExamHub(item, 'keys')"
              title="انقر لمعاينة نماذج الأسئلة ومفاتيح الحل المعتمدة"
            >
              <v-tooltip v-if="(item.versions || []).length > 4" location="top">
                <template #activator="{ props: vProps }">
                  <div v-bind="vProps" class="d-inline-flex flex-column align-center">
                    <span class="font-weight-bold text-body-2 text-on-surface">
                      {{ item.versions.length }} نموذج
                    </span>
                    <span class="text-caption font-mono text-medium-emphasis">
                      {{ item.versions[0].versionCode }} ← {{ item.versions[item.versions.length - 1].versionCode }}
                    </span>
                  </div>
                </template>
                <div style="max-width: 280px; white-space: normal;">
                  {{ item.versions.map(v => v.versionCode).join('، ') }}
                </div>
              </v-tooltip>
              <div v-else class="font-mono font-weight-bold text-body-2 text-truncate">
                {{ (item.versions || []).map(v => v.versionCode).join('، ') || '—' }}
              </div>

              <!-- مجموعات النماذج والتوزيع المناطقي -->
              <div v-if="item.model_groups && item.model_groups.length > 1" class="text-caption text-primary font-weight-medium">
                <v-tooltip location="top">
                  <template #activator="{ props: tProps }">
                    <span v-bind="tProps" class="cursor-pointer">
                      {{ item.model_groups.length }} مجموعات صعوبة
                    </span>
                  </template>
                  <div>
                    <div class="font-weight-black border-b pb-1 mb-1">جدول توزيع النماذج ومستويات الصعوبة:</div>
                    <div v-for="g in item.model_groups" :key="g.group_index" class="mb-1 text-caption">
                      <strong>{{ g.name }} (نماذج: {{ g.models_str }}):</strong>
                      <span class="ms-1 font-weight-bold text-amber-lighten-2">صعوبة: {{ g.difficulty_profile_ar }}</span>
                      <span v-if="g.target_regions && g.target_regions.length > 0" class="ms-1">
                        ({{ g.target_regions_str }})
                      </span>
                    </div>
                  </div>
                </v-tooltip>
              </div>

              <div class="text-caption font-weight-medium text-primary">
                {{ item.total_questions }} سؤال
              </div>
            </div>
          </template>

          <!-- Registered Students (Clickable to open Roster Tab) -->
          <template v-else-if="key === 'students_count'">
            <div
              class="cursor-pointer py-1 text-center"
              @click.stop="openExamHub(item, 'roster')"
              title="انقر لفتح كشف الطلاب وأرقام الجلوس"
            >
              <div class="font-weight-bold text-body-2 font-mono">
                {{ item.registered_students_count || 0 }} طالب
              </div>
              <div v-if="item.registered_students_count > 0" class="text-caption text-success">
                كشف معتمد
              </div>
              <div v-else class="text-caption text-medium-emphasis">
                يحتاج تسجيل
              </div>
            </div>
          </template>

          <!-- Grading Progress (Clickable to open Submissions Tab) -->
          <template v-else-if="key === 'progress'">
            <div
              class="cursor-pointer py-1"
              @click.stop="openExamHub(item, 'submissions')"
              title="انقر لاستعراض أوراق الإجابة المصححة"
            >
              <div class="d-flex align-center justify-center gap-2">
                <v-progress-linear
                  :model-value="item.submissions_total > 0 ? Math.min(100, Math.round((item.submissions_completed / item.submissions_total) * 100)) : 0"
                  color="success"
                  rounded
                  height="6"
                  style="width: 70px;"
                />
                <span class="text-caption font-weight-black font-mono">
                  {{ item.submissions_completed }}/{{ item.submissions_total }}
                </span>
              </div>
              <div v-if="item.average_score > 0" class="text-caption text-medium-emphasis mt-1">
                متوسط: <strong class="text-primary">{{ item.average_score }}%</strong>
              </div>
            </div>
          </template>

          <!-- Actions -->
        </template>
      </custom-data-table>
    </div>

    <!-- ════════════════════════════════════════════════════════════════ -->
    <!-- DIALOG: نافذة فحص وتجهيز الاختبار (تصميم وزاري رسمي موحّد)       -->
    <!-- ════════════════════════════════════════════════════════════════ -->
    <custom-dialog
      v-model="detailsDialog"
      :title="`فحص وتجهيز الاختبار — ${activeExam?.title || ''}`"
      width="1340"
      height="94vh"
    >
      <div class="d-flex flex-column" style="height: 100%;">
        <!-- شريط تعريف الاختبار الرسمي -->
        <div class="official-hub-header rounded-lg pa-3 px-4 mb-3 d-flex align-center justify-space-between flex-wrap gap-3">
          <div class="d-flex align-center flex-wrap gap-3 text-caption text-medium-emphasis">
            <span class="d-inline-flex align-center gap-1 text-primary font-weight-medium">
              <v-icon size="15" color="primary">mdi-book-open-page-variant-outline</v-icon>
              {{ activeExam?.subject_name || '—' }}
            </span>
            <span class="text-disabled">•</span>
            <span class="d-inline-flex align-center gap-1">
              <v-icon size="14">mdi-calendar-blank-outline</v-icon>
              {{ activeExam?.year_name || '—' }}
            </span>
            <template v-if="activeExam?.governorate">
              <span class="text-disabled">•</span>
              <span class="d-inline-flex align-center gap-1">
                <v-icon size="14">mdi-map-marker-outline</v-icon>
                {{ activeExam.governorate }}{{ activeExam.directorate ? ` — ${activeExam.directorate}` : '' }}
              </span>
            </template>
            <template v-if="activeExam?.uniqueCode">
              <span class="text-disabled">•</span>
              <span class="font-mono">{{ activeExam.uniqueCode }}</span>
            </template>
          </div>

          <div class="d-flex align-center gap-2">
            <v-chip
              v-if="examDetails?.versions?.length"
              label
              size="small"
              color="primary"
              variant="tonal"
              class="font-mono"
            >
              {{ examDetails.versions.length }} نموذج
            </v-chip>
            <v-chip
              label
              size="small"
              color="teal-darken-1"
              variant="tonal"
              class="font-mono"
            >
              {{ totalStudentsCount || examDetails?.registered_students_count || examDetails?.registered_students?.length || 0 }} طالب
            </v-chip>
          </div>
        </div>

        <!-- شريط التبويبات المتسلسل الرسمي (أيقونات وتسلسل بدون خطوط عريضة) -->
        <div class="pb-3">
          <div class="exam-hub-nav-container">
            <button
              type="button"
              class="exam-hub-nav-item"
              :class="{ 'is-active': hubActiveTab === 'questions' }"
              @click="hubActiveTab = 'questions'; visitedTabs.add('questions')"
            >
              <span class="hub-step-num">1</span>
              <v-icon size="17" class="nav-icon">mdi-file-document-outline</v-icon>
              <span>ورقة الأسئلة (الكراسة)</span>
            </button>

            <button
              type="button"
              class="exam-hub-nav-item"
              :class="{ 'is-active': hubActiveTab === 'template' }"
              @click="hubActiveTab = 'template'; visitedTabs.add('template')"
            >
              <span class="hub-step-num">2</span>
              <v-icon size="17" class="nav-icon">mdi-card-text-outline</v-icon>
              <span>ورقة التظليل (OMR)</span>
            </button>

            <button
              type="button"
              class="exam-hub-nav-item"
              :class="{ 'is-active': hubActiveTab === 'roster' }"
              @click="hubActiveTab = 'roster'; visitedTabs.add('roster')"
            >
              <span class="hub-step-num">3</span>
              <v-icon size="17" class="nav-icon">mdi-account-school-outline</v-icon>
              <span>كشف الطلاب والجلوس</span>
            </button>

            <button
              type="button"
              class="exam-hub-nav-item"
              :class="{ 'is-active': hubActiveTab === 'keys' }"
              @click="hubActiveTab = 'keys'; visitedTabs.add('keys')"
            >
              <span class="hub-step-num">4</span>
              <v-icon size="17" class="nav-icon">mdi-key-variant</v-icon>
              <span>النماذج ومفاتيح الحل</span>
            </button>
          </div>
        </div>

        <v-card-text class="pa-3 pa-md-4 exam-hub-body flex-grow-1 overflow-y-auto rounded-lg border">
          <div v-if="loadingDetails" class="text-center py-12">
            <v-progress-circular indeterminate color="primary" size="40" class="mb-3" />
            <p class="text-body-2 font-weight-medium text-medium-emphasis">جاري تجهيز بيانات الاختبار والطلاب والنماذج...</p>
          </div>

          <div v-else-if="examDetails">
            <!-- TAB 1: ورقة الأسئلة الرسمية (الكراسة) -->
            <ExamBookletTab
              v-show="hubActiveTab === 'questions'"
              ref="bookletTabRef"
              :active-exam="activeExam"
              :exam-details="examDetails"
              v-model:active-version-tab="activeVersionTab"
              :selected-sheet-layout="bubbleSheetTabRef?.selectedSheetLayout || 'compact_a5'"
              :get-omr-element="() => bubbleSheetTabRef?.getPrintableElement()"
              @switch-tab="(tab) => { hubActiveTab = tab; visitedTabs.add(tab) }"
              @seed-students="seedSampleStudents"
            />

            <!-- TAB 2: توليد ومعاينة ورقة التظليل -->
            <ExamBubbleSheetTab
              v-show="hubActiveTab === 'template'"
              ref="bubbleSheetTabRef"
              :active-exam="activeExam"
              :exam-details="examDetails"
              @seed-students="seedSampleStudents"
              @refresh-details="() => fetchExamHubDetails(activeExam)"
            />

            <!-- TAB 3: كشف الطلاب (lazy mount — only when first visited) -->
            <ExamStudentsRosterTab
              v-if="visitedTabs.has('roster')"
              v-show="hubActiveTab === 'roster'"
              ref="rosterTabRef"
              :active-exam="activeExam"
              :exam-details="examDetails"
              :seeding-students="seedingStudents"
              @switch-to-template="(mode) => { hubActiveTab = 'template'; nextTick(() => bubbleSheetTabRef?.setMode(mode)); }"
              @select-student-for-sheet="(st) => { hubActiveTab = 'template'; nextTick(() => bubbleSheetTabRef?.setStudent(st.id)); }"
              @seed-students="seedSampleStudents"
            />

            <!-- TAB 4: مفاتيح الحل (lazy mount — only when first visited) -->
            <ExamAnswerKeysTab
              v-if="visitedTabs.has('keys')"
              v-show="hubActiveTab === 'keys'"
              ref="answerKeysTabRef"
              :active-exam="activeExam"
              :exam-details="examDetails"
              v-model:active-version-tab="activeVersionTab"
              @open-question-paper-modal="() => { hubActiveTab = 'questions'; visitedTabs.add('questions'); }"
            />
          </div>
        </v-card-text>
      </div>

      <template #actions>
        <div class="d-flex justify-space-between align-center flex-wrap gap-2 w-100">
          <div class="text-caption text-medium-emphasis">
            نظام التصحيح الضوئي المعتمد — بنك الأسئلة والتقويم التربوي
          </div>
          <div class="d-flex align-center gap-2">
            <custom-btn
              type="cancel"
              variant="outlined"
              label="إغلاق النافذة"
              :click="() => detailsDialog = false"
            />
          </div>
        </div>
      </template>
    </custom-dialog>

    <!-- ════════════════════════════════════════════════════════════════ -->
    <!-- DIALOG: نموذج إنشاء طلب طباعة رسمي للاختبار (المرحلة 2)       -->
    <!-- ════════════════════════════════════════════════════════════════ -->
    <CreatePrintOrderDialog
      v-model="printOrderDialog"
      :exam="selectedExamForPrint"
      @order-created="onPrintOrderCreated"
    />
  </div>
</template>

<script setup>
import { ref, computed, watch, onMounted, nextTick, getCurrentInstance } from 'vue'
import { useRouter, useRoute } from 'vue-router'
import api from '@/services/omr/client.js'
import CreatePrintOrderDialog from './components/CreatePrintOrderDialog.vue'
import ExamBookletTab from './exam_hub/ExamBookletTab.vue'
import ExamStudentsRosterTab from './exam_hub/ExamStudentsRosterTab.vue'
import ExamBubbleSheetTab from './exam_hub/ExamBubbleSheetTab.vue'
import ExamAnswerKeysTab from './exam_hub/ExamAnswerKeysTab.vue'
const router = useRouter(), route = useRoute(), instance = getCurrentInstance()
const showAlert = (type, payload) => instance?.appContext?.config?.globalProperties?.$alert?.(type, payload)

const loading = ref(false)
// Track visited tabs for lazy mounting — tabs only mount when first visited
const visitedTabs = ref(new Set(['questions', 'template']))
const exams = ref([])
const searchQuery = ref('')
const filterInstitutionType = ref('all')
const filterStage = ref(null)
const filterClassTrack = ref(null)
const filterSubject = ref(null)

const filterCollege = ref(null)
const filterDepartment = ref(null)
const filterSpecialization = ref(null)
const filterSemesterSubject = ref(null)

const filterInstituteField = ref(null)
const filterInstituteEducationSystem = ref(null)
const filterInstituteSpecialization = ref(null)
const filterInstituteSubject = ref(null)

const subjectFilterParam = computed(() => {
  const p = {}
  if (filterClassTrack.value) p.class_track = filterClassTrack.value
  if (filterStage.value) p.stage = filterStage.value
  return Object.keys(p).length > 0 ? p : null
})

const instituteSpecParam = computed(() => {
  const p = {}
  if (filterInstituteField.value) p.field = filterInstituteField.value
  if (filterInstituteEducationSystem.value) p.education_system = filterInstituteEducationSystem.value
  return Object.keys(p).length ? p : null
})

const instituteSubjectParam = computed(() => {
  if (filterInstituteField.value) return { field: filterInstituteField.value }
  return null
})

let _fetchDebounceTimer = null
const debouncedFetchExams = () => {
  if (_fetchDebounceTimer) clearTimeout(_fetchDebounceTimer)
  _fetchDebounceTimer = setTimeout(() => {
    fetchExams()
  }, 180)
}

const filterGovernorate = ref(null)
const filterDirectorate = ref(null)
const filterOrganization = ref(null)
const filterExamCenter = ref(null)
const centerFilterParam = computed(() => {
  const p = {}
  if (filterGovernorate.value) p.governorate = filterGovernorate.value
  if (filterDirectorate.value) p.directorate = filterDirectorate.value
  return Object.keys(p).length > 0 ? p : null
})

const isSchoolFilter = computed(() => {
  return !filterInstitutionType.value || filterInstitutionType.value === 'all' || filterInstitutionType.value === 'school'
})

const isOrgDisabled = computed(() => {
  if (isSchoolFilter.value) {
    return !filterGovernorate.value || !filterDirectorate.value
  }
  return !filterGovernorate.value
})

const orgFieldLabel = computed(() => {
  if (filterInstitutionType.value === 'university') return 'الجامعة / الكلية'
  if (filterInstitutionType.value === 'institute') return 'المعهد / مركز التدريب'
  return 'المدرسة / المركز الامتحاني'
})

const orgPlaceholder = computed(() => {
  const typeLabel = filterInstitutionType.value === 'university'
    ? 'الكلية / الجامعة'
    : (filterInstitutionType.value === 'institute' ? 'المعهد / المركز' : 'المدرسة / المركز الامتحاني')
  if (isSchoolFilter.value) {
    if (!filterGovernorate.value) return 'المدرسة / المركز (اختر المحافظة أولاً)'
    if (!filterDirectorate.value) return 'المدرسة / المركز (اختر المديرية أولاً)'
    return `${typeLabel} (التابعة للمديرية)`
  }
  if (!filterGovernorate.value) return 'المؤسسة (اختر المحافظة أولاً)'
  return `${typeLabel} (التابعة للمحافظة)`
})

const orgParam = computed(() => {
  const p = {}
  if (filterInstitutionType.value && filterInstitutionType.value !== 'all') {
    p.institution_type = filterInstitutionType.value
  } else {
    p.institution_type = 'school'
  }
  if (filterGovernorate.value) p.governorate = filterGovernorate.value
  if (isSchoolFilter.value && filterDirectorate.value) p.directorate = filterDirectorate.value
  return Object.keys(p).length > 0 ? p : undefined
})

const onGovernorateChange = () => {
  filterDirectorate.value = null
  filterOrganization.value = null
  filterExamCenter.value = null
}
const onDirectorateChange = () => {
  filterOrganization.value = null
  filterExamCenter.value = null
}
const onInstitutionTypeChange = () => {
  filterGovernorate.value = null
  filterDirectorate.value = null
  filterOrganization.value = null
  filterExamCenter.value = null
  filterStage.value = null
  filterClassTrack.value = null
  filterSubject.value = null
  filterCollege.value = null
  filterDepartment.value = null
  filterSpecialization.value = null
  filterSemesterSubject.value = null
  filterInstituteField.value = null
  filterInstituteEducationSystem.value = null
  filterInstituteSpecialization.value = null
  filterInstituteSubject.value = null
}

const onStageChange = () => {
  filterClassTrack.value = null
  filterSubject.value = null
}

const onClassTrackChange = () => {
  filterSubject.value = null
}

const onCollegeChange = () => {
  filterDepartment.value = null
  filterSpecialization.value = null
  filterSemesterSubject.value = null
}

const onDepartmentChange = () => {
  filterSpecialization.value = null
  filterSemesterSubject.value = null
}

const onSpecializationChange = () => {
  filterSemesterSubject.value = null
}

const onInstituteFieldChange = () => {
  filterInstituteEducationSystem.value = null
  filterInstituteSpecialization.value = null
  filterInstituteSubject.value = null
}

const onInstituteEducationSystemChange = () => {
  filterInstituteSpecialization.value = null
}

// Dialog State
const detailsDialog = ref(false)
const loadingDetails = ref(false)
const activeExam = ref(null)
const examDetails = ref(null)
const hubActiveTab = ref('questions') // 4 focused tabs: 'questions', 'template', 'roster', 'keys'
const activeVersionTab = ref(0)
const seedingStudents = ref(false)

// Dialog State - Print Order Creation Dialog (المرحلة 2)
const printOrderDialog = ref(false)
const selectedExamForPrint = ref(null)
const savedPrintOrders = ref([])

const loadSavedPrintOrders = async () => {
  try {
    const res = await api.get('/api/omr/print-orders/')
    if (res.data && res.data.success) {
      savedPrintOrders.value = res.data.results || []
    }
  } catch (err) {
    console.error('Failed to load print orders in exams view:', err)
  }
}

const getExamPrintOrder = (exam) => {
  if (!exam) return null
  if (exam.print_order) return exam.print_order
  return (savedPrintOrders.value || []).find(o => 
    String(o.exam_id) === String(exam.id) || 
    (o.exam_code && o.exam_code === exam.uniqueCode) ||
    (o.order_number && exam.uniqueCode && o.order_number.includes(exam.uniqueCode))
  )
}

const openCreatePrintOrderDialog = (exam) => {
  const existingOrder = getExamPrintOrder(exam)
  selectedExamForPrint.value = {
    ...exam,
    return_reason: existingOrder?.return_reason || '',
    return_notes: existingOrder?.return_notes || '',
    order_number: existingOrder?.order_number || '',
    scheduled_print_date: existingOrder?.scheduled_print_date || '',
    press_name: existingOrder?.press_name || '',
    responsible_officer: existingOrder?.responsible_officer || '',
    existing_order: existingOrder,
  }
  printOrderDialog.value = true
}

const onPrintOrderCreated = async () => {
  await loadSavedPrintOrders()
  await fetchExams()
}

// Subcomponent template refs
const bookletTabRef = ref(null)
const bubbleSheetTabRef = ref(null)
const rosterTabRef = ref(null)
const answerKeysTabRef = ref(null)

const currentVersionObj = computed(() => {
  if (!examDetails.value || !examDetails.value.versions) return null
  return examDetails.value.versions[activeVersionTab.value] || examDetails.value.versions[0]
})

const totalStudentsCount = computed(() => {
  return rosterTabRef.value?.totalStudentsCount || examDetails.value?.registered_students_count || (examDetails.value?.registered_students?.length || 0)
})

const headers = computed(() => [
  { title: "عنوان الاختبار", key: "exam_info", sortable: true, width: "210px" },
  { title: "المادة", key: "subject_info", sortable: true, align: "center", width: "120px" },
  { title: "المحافظة", key: "governorate", sortable: true, align: "center", width: "120px" },
  { title: "المديرية", key: "directorate", sortable: true, align: "center", width: "135px" },
  { title: "المركز الامتحاني / المدرسة", key: "school_center", sortable: true, width: "180px" },
  { title: "النماذج ومجموعاتها", key: "versions_info", sortable: false, align: "center", width: "145px" },
  { title: "كشف الطلاب", key: "students_count", sortable: true, align: "center", width: "90px" },
  { title: "حالة التصحيح", key: "progress", sortable: false, align: "center", width: "90px" },
])

const examActionList = (item) => {
  const order = getExamPrintOrder(item)
  const list = []
  if (order) {
    if (order.status === 'failed' || order.status === 'returned') {
      list.push(
        { title_ar: 'تعديل وإعادة إرسال المرتجع', title_en: 'Edit Returned Order', click: () => openCreatePrintOrderDialog(item) },
        { title_ar: 'عرض سبب الإرجاع في السجل', title_en: 'View Return Reason', click: () => goToPrintRegistry(item, 'all') },
      )
    } else if (order.status === 'pending') {
      list.push({ title_ar: 'متابعة واعتماد الطلب', title_en: 'Review Order', click: () => goToPrintRegistry(item, 'all') })
    } else if (order.status === 'scheduled') {
      list.push({ title_ar: 'استعراض الأمر المجدول', title_en: 'View Scheduled Order', click: () => goToPrintRegistry(item, 'scheduled') })
    } else if (order.status === 'ready' || order.status === 'printing') {
      list.push({ title_ar: 'الانتقال لأمر الطباعة المستحق', title_en: 'Go to Due Order', click: () => goToPrintRegistry(item, 'due') })
    } else {
      list.push({ title_ar: 'استعراض الأمر المعتمد', title_en: 'View Approved Order', click: () => goToPrintRegistry(item, 'completed') })
    }
  } else {
    list.push({ title_ar: 'إنشاء طلب طباعة رسمي', title_en: 'Create Print Order', click: () => openCreatePrintOrderDialog(item) })
  }
  list.push({ title_ar: 'فحص وتجهيز الاختبار (كراسة، كشوفات، مفاتيح)', title_en: 'Inspect Exam Hub', click: () => openExamHub(item, 'questions') })
  return list
}

const activeDisplayGovernorate = (item) => {
  return item.governorate || 'كافة المحافظات'
}

const activeDisplayDirectorate = (item) => {
  return item.directorate || 'كافة المديريات'
}

const activeDisplaySchool = (item) => {
  return item.school_center || item.primary_school || 'جميع مراكز المديرية'
}

const filteredExams = computed(() => {
  let list = exams.value
  if (filterInstitutionType.value && filterInstitutionType.value !== 'all') {
    list = list.filter(e => e.institution_type === filterInstitutionType.value)
  }
  if (searchQuery.value && searchQuery.value.trim()) {
    const q = searchQuery.value.trim().toLowerCase()
    list = list.filter(e =>
      (e.title && e.title.toLowerCase().includes(q)) ||
      (e.uniqueCode && e.uniqueCode.toLowerCase().includes(q)) ||
      (e.subject_name && e.subject_name.toLowerCase().includes(q)) ||
      (e.governorate && e.governorate.toLowerCase().includes(q)) ||
      (e.directorate && e.directorate.toLowerCase().includes(q)) ||
      (e.primary_school && e.primary_school.toLowerCase().includes(q)) ||
      (e.school_center && e.school_center.toLowerCase().includes(q)) ||
      (e.schools_list && e.schools_list.some(s => s.toLowerCase().includes(q))) ||
      (e.directorates_list && e.directorates_list.some(d => d.toLowerCase().includes(q))) ||
      (e.governorates_list && e.governorates_list.some(g => g.toLowerCase().includes(q)))
    )
  }
  return list
})

const examsPage = ref(1)
const examsPageSize = ref(10)
const examsTableItems = ref({
  results: [],
  count: 0,
  pagination: {
    count: 0,
    total: 0,
    num_pages: 1,
    current_page: 1,
  },
})

const getExamsData = async (params = {}) => {
  const p = params?.params || params || {}
  if (p.search !== undefined) {
    searchQuery.value = (p.search || '').trim()
  }
  const page = Number(p.page) || examsPage.value || 1
  const pageSize = Number(p.page_size) || examsPageSize.value || 10
  examsPage.value = page
  examsPageSize.value = pageSize

  const all = filteredExams.value || []
  const total = all.length
  const numPages = Math.ceil(total / pageSize) || 1
  const validPage = Math.min(Math.max(1, page), numPages)
  const start = (validPage - 1) * pageSize

  examsTableItems.value = {
    results: all.slice(start, start + pageSize),
    count: total,
    pagination: {
      count: total,
      total: total,
      num_pages: numPages,
      current_page: validPage,
    },
  }
  return examsTableItems.value
}

watch(filteredExams, () => {
  examsPage.value = 1
  getExamsData({ page: 1, page_size: examsPageSize.value })
}, { immediate: true })

const resetFilters = () => {
  searchQuery.value = ''
  filterGovernorate.value = null
  filterDirectorate.value = null
  filterOrganization.value = null
  filterExamCenter.value = null
  filterInstitutionType.value = 'all'
  filterStage.value = null
  filterClassTrack.value = null
  filterSubject.value = null
  filterCollege.value = null
  filterDepartment.value = null
  filterSpecialization.value = null
  filterSemesterSubject.value = null
  filterInstituteField.value = null
  filterInstituteEducationSystem.value = null
  filterInstituteSpecialization.value = null
  filterInstituteSubject.value = null
  fetchExams()
}

const fetchExams = async () => {
  loading.value = true
  try {
    const params = {}
    if (filterGovernorate.value) {
      params.governorate = filterGovernorate.value
    }
    if (filterDirectorate.value) {
      params.directorate = filterDirectorate.value
    }
    if (isSchoolFilter.value && filterExamCenter.value) {
      params.center_id = filterExamCenter.value
    } else if (!isSchoolFilter.value && filterOrganization.value) {
      params.school = filterOrganization.value
    }
    if (filterInstitutionType.value && filterInstitutionType.value !== 'all') {
      params.institution_type = filterInstitutionType.value
    }
    if (searchQuery.value && searchQuery.value.trim()) {
      params.search = searchQuery.value.trim()
    }
    if (filterInstitutionType.value === 'school') {
      if (filterStage.value) params.stage = filterStage.value
      if (filterClassTrack.value) params.class_track = filterClassTrack.value
      if (filterSubject.value) params.subject = filterSubject.value
    } else if (filterInstitutionType.value === 'university') {
      if (filterCollege.value) params.college = filterCollege.value
      if (filterDepartment.value) params.department = filterDepartment.value
      if (filterSpecialization.value) params.specialization = filterSpecialization.value
      if (filterSemesterSubject.value) params.semester_subject = filterSemesterSubject.value
    } else if (filterInstitutionType.value === 'institute') {
      if (filterInstituteField.value) params.institute_field = filterInstituteField.value
      if (filterInstituteEducationSystem.value) params.institute_education_system = filterInstituteEducationSystem.value
      if (filterInstituteSpecialization.value) params.institute_specialization = filterInstituteSpecialization.value
      if (filterInstituteSubject.value) params.institute_subject = filterInstituteSubject.value
    } else {
      if (filterSubject.value) params.subject = filterSubject.value
    }

    const resp = await api.get('/api/omr/exam-linking/', { params })
    if (resp.data && resp.data.results) {
      exams.value = resp.data.results
    }
  } catch (err) {
    showAlert('errorData', { message: err?.response?.data?.message || 'تعذر جلب الاختبارات وفق الفلاتر المحددة' })
  } finally {
    loading.value = false
  }
}

const openExamHub = async (exam, tab = 'questions') => {
  activeExam.value = exam
  detailsDialog.value = true
  loadingDetails.value = true
  hubActiveTab.value = tab
  visitedTabs.value.add(tab)
  activeVersionTab.value = 0

  try {
    const resp = await api.get(`/api/omr/exam-linking/${exam.id}/`)
    examDetails.value = { ...resp.data, ...(resp.data?.exam || {}) }
    if (resp.data && resp.data.exam) {
      activeExam.value = { ...activeExam.value, ...resp.data.exam }
    }
    await nextTick()
    if (tab === 'roster' && rosterTabRef.value?.fetchExamStudents) {
      rosterTabRef.value.fetchExamStudents({ page: 1, page_size: 10 })
    }
  } catch (err) {
    console.error('Failed to load exam details:', err)
  } finally {
    loadingDetails.value = false
  }
}

const fetchExamHubDetails = async (exam) => {
  if (!exam?.id) return
  try {
    const resp = await api.get(`/api/omr/exam-linking/${exam.id}/`)
    examDetails.value = { ...resp.data, ...(resp.data?.exam || {}) }
    if (resp.data && resp.data.exam) {
      activeExam.value = { ...activeExam.value, ...resp.data.exam }
    }
  } catch (err) {
    console.error('Failed to reload exam hub details:', err)
  }
}

const seedSampleStudents = async () => {
  if (!activeExam.value) return
  seedingStudents.value = true
  try {
    await api.post(`/api/omr/exam-linking/${activeExam.value.id}/seed-students/`)
    await fetchExamHubDetails(activeExam.value)
    if (rosterTabRef.value?.fetchExamStudents) {
      rosterTabRef.value.fetchExamStudents({ page: 1, page_size: 10 })
    }
    fetchExams()
  } catch (err) {
    console.error('Failed to seed students:', err)
  } finally {
    seedingStudents.value = false
  }
}

const goToPrintRegistry = (exam, subtab = 'due') => {
  if (!exam?.id) return
  const target = `/omr-print-registry?view=orders&tab=exams&subtab=${subtab}`
  router.push(target).catch(() => {
    window.location.href = target
  })
}

onMounted(async () => {
  if (route.query.search) {
    searchQuery.value = String(route.query.search)
  }
  await Promise.all([
    fetchExams(),
    loadSavedPrintOrders(),
  ])
  const targetId = route.query.open_exam_id || route.query.exam_id || route.query.examId
  if (targetId) {
    const targetExam = exams.value.find(e => String(e.id) === String(targetId))
    if (targetExam) {
      const targetTab = route.query.tab || 'questions'
      openExamHub(targetExam, targetTab)
    }
  }
})
</script>

<style scoped>
.qb-omr-exams-linking-v4 {
  color: rgb(var(--v-theme-on-surface));
}

.stat-card {
  background: rgb(var(--v-theme-surface)) !important;
  border: 1px solid rgba(var(--v-border-color), 0.12);
  transition: transform 0.2s, box-shadow 0.2s;
}

.stat-card:hover {
  transform: translateY(-2px);
  box-shadow: 0 6px 20px rgba(0, 0, 0, 0.05);
}

.main-card {
  background: rgb(var(--v-theme-surface)) !important;
  border: 1px solid rgba(var(--v-border-color), 0.12);
  box-shadow: 0 4px 15px rgba(0, 0, 0, 0.03);
}

.hover-row:hover {
  background: rgba(var(--v-theme-primary), 0.03) !important;
}

.table-header-row th {
  background: rgba(var(--v-theme-surface-variant), 0.3) !important;
  padding: 12px 16px !important;
}

.omr-preview-viewport {
  min-height: 480px;
  max-height: 680px;
  background: #f1f3f5;
}

.sheet-artboard-container {
  display: inline-block;
  background: #ffffff;
  padding: 8px;
}

.option-badge {
  background: rgba(var(--v-theme-on-surface), 0.05);
  border: 1px solid rgba(var(--v-border-color), 0.1);
}

.option-correct {
  background: rgba(var(--v-theme-success), 0.12) !important;
  border-color: rgba(var(--v-theme-success), 0.3) !important;
  color: rgb(var(--v-theme-success)) !important;
  font-weight: bold;
}

.gap-1 { gap: 4px; }
.gap-2 { gap: 8px; }
.gap-3 { gap: 12px; }
.gap-4 { gap: 16px; }

.font-mono {
  font-family: monospace, monospace;
}

.unified-table-chip {
  border-radius: 6px !important;
  font-weight: 700 !important;
}

.answer-key-pill {
  white-space: nowrap;
  min-width: 54px;
  justify-content: center;
  border-color: rgba(var(--v-border-color), 0.12) !important;
  background: rgba(var(--v-theme-surface-variant), 0.12) !important;
  transition: all 0.15s ease;
}

.answer-key-pill:hover {
  background: rgba(var(--v-theme-primary), 0.08) !important;
  border-color: rgba(var(--v-theme-primary), 0.3) !important;
}

.action-icon-btn {
  transition: transform 0.18s cubic-bezier(0.4, 0, 0.2, 1), box-shadow 0.18s ease !important;
}

.action-icon-btn:hover {
  transform: translateY(-2px);
  box-shadow: 0 4px 10px rgba(0, 0, 0, 0.12) !important;
}

.cursor-pointer {
  cursor: pointer;
}

.exam-row-title-trigger {
  transition: opacity 0.15s ease;
}

.exam-row-title-trigger:hover .exam-clickable-title {
  color: rgb(var(--v-theme-primary)) !important;
  text-decoration: underline;
}

/* ── Lightweight Navigation Bar in Exam Hub Dialog ── */
.exam-hub-nav-bar {
  direction: rtl;
}

.exam-hub-nav-container {
  display: flex;
  align-items: center;
  background: #ffffff;
  border: 1px solid #e2e8f0;
  border-radius: 12px;
  padding: 5px;
  gap: 6px;
  box-shadow: 0 1px 3px rgba(0, 0, 0, 0.04);
}

.exam-hub-nav-item {
  flex: 1;
  display: flex;
  align-items: center;
  justify-content: center;
  gap: 7px;
  padding: 9px 12px;
  border-radius: 8px;
  cursor: pointer;
  font-size: 0.84rem;
  font-weight: 600;
  color: #64748b;
  background: transparent;
  border: 1px solid transparent;
  transition: all 0.2s ease;
  user-select: none;
  white-space: nowrap;
}

.official-hub-header {
  background: rgba(var(--v-theme-primary), 0.045);
  border: 1px solid rgba(var(--v-theme-primary), 0.16);
  border-inline-start: 3px solid rgb(var(--v-theme-primary));
}

.exam-hub-body {
  background: rgba(var(--v-theme-on-surface), 0.02);
  border-color: rgba(var(--v-border-color), 0.14) !important;
}

.exam-hub-nav-container {
  display: grid;
  grid-template-columns: repeat(4, minmax(0, 1fr));
  gap: 8px;
}

.exam-hub-nav-item {
  display: flex;
  align-items: center;
  gap: 8px;
  padding: 9px 12px;
  border-radius: 8px;
  border: 1px solid rgba(var(--v-border-color), 0.22);
  background: rgb(var(--v-theme-surface));
  color: rgba(var(--v-theme-on-surface), 0.78);
  font-size: 0.83rem;
  font-weight: 400;
  cursor: pointer;
  transition: border-color 0.15s ease, background-color 0.15s ease, color 0.15s ease;
  text-align: right;
}

.exam-hub-nav-item:hover {
  border-color: rgba(var(--v-theme-primary), 0.42);
  color: rgb(var(--v-theme-on-surface));
}

.exam-hub-nav-item.is-active {
  background: rgba(var(--v-theme-primary), 0.06);
  color: rgb(var(--v-theme-primary));
  font-weight: 500;
  border-color: rgb(var(--v-theme-primary));
}

.exam-hub-nav-item.is-active .nav-icon {
  color: rgb(var(--v-theme-primary)) !important;
}

.hub-step-num {
  width: 22px;
  height: 22px;
  border-radius: 6px;
  background: rgba(var(--v-theme-on-surface), 0.08);
  color: rgba(var(--v-theme-on-surface), 0.7);
  font-size: 0.74rem;
  font-weight: 500;
  font-family: ui-monospace, SFMono-Regular, Menlo, monospace;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  flex-shrink: 0;
}

.exam-hub-nav-item.is-active .hub-step-num {
  background: rgb(var(--v-theme-primary));
  color: #ffffff;
}

@media (max-width: 1100px) {
  .exam-hub-nav-container {
    display: grid;
    grid-template-columns: repeat(2, 1fr);
  }
}

@media (max-width: 600px) {
  .exam-hub-nav-container {
    grid-template-columns: 1fr;
  }
}

/* ── Compact & Refined Table Action Buttons ── */
:deep(.table-actions-cell) {
  min-height: 30px;
}

:deep(.table-action-btn),
.table-action-btn {
  height: 28px !important;
  min-height: 28px !important;
  font-size: 0.74rem !important;
  letter-spacing: 0 !important;
  padding: 0 8px !important;
  border-radius: 6px !important;
  box-shadow: none !important;
  text-transform: none !important;
  transition: all 0.15s ease-in-out !important;
}

:deep(.table-action-btn:hover),
.table-action-btn:hover {
  transform: translateY(-1px);
}

:deep(.table-action-btn .v-icon),
.table-action-btn .v-icon {
  font-size: 14px !important;
  width: 14px !important;
  height: 14px !important;
  margin-inline-end: 4px !important;
}

:deep(.table-action-icon-btn),
.table-action-icon-btn {
  height: 28px !important;
  width: 28px !important;
  min-width: 28px !important;
  max-width: 28px !important;
  padding: 0 !important;
  border-radius: 6px !important;
}

:deep(.table-action-icon-btn .v-icon),
.table-action-icon-btn .v-icon {
  font-size: 15px !important;
  width: 15px !important;
  height: 15px !important;
  margin: 0 !important;
}
</style>
