<template>
  <div class="qb-import-container">
    <!-- Unified Integrated Import Shell: Tabs merged seamlessly with workspace below -->
    <div class="qb-import-shell rounded-2xl border bg-surface overflow-hidden">
      <!-- Attached Integrated Mode Tabs -->
      <div class="qb-import-tabs-bar">
        <v-tabs
          v-model="importTabMode"
          grow
          color="primary"
          hide-slider
          height="52"
          class="qb-import-tabs"
        >
          <v-tab value="bank" class="qb-import-tab font-weight-bold">
            <v-icon start size="20">mdi-database-import-outline</v-icon>
            <span>استيراد بنك الأسئلة</span>
          </v-tab>
          <v-tab value="ready-models" class="qb-import-tab font-weight-bold">
            <v-icon start size="20">mdi-file-excel-box-outline</v-icon>
            <span>استيراد نماذج الاختبار الجاهزة (Excel)</span>
            <v-chip
              v-if="appendExamId"
              size="x-small"
              color="primary"
              variant="tonal"
              class="ms-2 font-weight-medium font-mono"
            >
              #{{ appendExamId }}
            </v-chip>
          </v-tab>
        </v-tabs>
      </div>

      <div class="qb-import-workspace pa-4 pa-md-5">
        <!-- MODE 2: Ready-Made Exam Models Importer -->
        <ReadyModelsImportPanel
          v-if="importTabMode === 'ready-models'"
          :append-exam-id="appendExamId"
          :append-exam-title="appendExamTitle"
        />

        <!-- MODE 1: Existing Bank Questions Importer -->
        <v-row v-else class="align-stretch">
      <!-- Academic Classification Sidebar -->
      <v-col cols="12" md="4" lg="4">
        <v-card rounded="xl" variant="outlined" class="pa-4 pa-md-5 h-100 d-flex flex-column justify-space-between bg-surface border">
          <div>
            <div class="d-flex align-center gap-2 mb-4 pb-3 border-b">
              <v-icon color="primary" size="22">mdi-sitemap</v-icon>
              <h3 class="text-subtitle-1 font-weight-bold mb-0">التصنيف الأكاديمي</h3>
            </div>

            <v-form ref="formRef">
              <!-- Institution Type Selector -->
              <div class="mb-4">
                <v-btn-toggle
                  v-model="form.institution_type"
                  mandatory
                  color="primary"
                  variant="outlined"
                  density="compact"
                  rounded="lg"
                  class="w-100 d-flex"
                  @update:model-value="onInstitutionTypeToggle"
                >
                  <v-btn value="school" class="flex-grow-1 font-weight-bold text-caption px-2" style="min-width: 0;">مدرسي</v-btn>
                  <v-btn value="university" class="flex-grow-1 font-weight-bold text-caption px-2" style="min-width: 0;">جامعي</v-btn>
                  <v-btn value="institute" class="flex-grow-1 font-weight-bold text-caption px-2" style="min-width: 0;">معاهد</v-btn>
                </v-btn-toggle>
              </div>

              <!-- School Fields -->
              <template v-if="form.institution_type === 'school'">
                <auto-list
                  v-model="form.stageId"
                  name="Stage"
                  label="المرحلة الدراسية"
                  cols="12"
                  :add="false"
                  @update:model-value="onStageChange"
                />

                <auto-list
                  :key="`ct-${form.stageId || 'none'}-${sectorSwitchKey}`"
                  v-model="form.classTrackId"
                  name="ClassTrackByStage"
                  :param="form.stageId"
                  label="الصف والمسار"
                  cols="12"
                  :add="false"
                  :disabled="!form.stageId"
                  @update:model-value="onClassTrackChange"
                />

                <auto-list
                  :key="`subj-${form.stageId || 'none'}-${form.classTrackId || 'none'}-${sectorSwitchKey}`"
                  v-model="form.subjectId"
                  name="Subject"
                  :param="schoolSubjectParam"
                  label="المادة الدراسية"
                  cols="12"
                  :add="false"
                  :disabled="!form.classTrackId"
                  @update:model-value="onSubjectChange"
                />

                <auto-list
                  v-model="form.semesterId"
                  name="Semester"
                  label="الفصل الدراسي"
                  cols="12"
                  :add="false"
                />
              </template>

              <!-- University Fields -->
              <template v-if="form.institution_type === 'university'">
                <auto-list
                  v-model="form.collegeId"
                  name="College"
                  label="الكلية الجامعية"
                  cols="12"
                  :add="false"
                  @update:model-value="onCollegeChange"
                />

                <auto-list
                  v-model="form.departmentId"
                  name="DepartmentByCollege"
                  :param="form.collegeId"
                  label="القسم الأكاديمي"
                  cols="12"
                  :add="false"
                  :disabled="!form.collegeId"
                  @update:model-value="form.specializationId = null"
                />

                <auto-list
                  v-model="form.specializationId"
                  name="Specialization"
                  :param="form.departmentId"
                  label="التخصص"
                  cols="12"
                  :add="false"
                  :disabled="!form.departmentId"
                  @update:model-value="form.semesterSubjectId = null"
                />

                <auto-list
                  v-model="form.semesterSubjectId"
                  name="SemesterSubject"
                  :param="form.specializationId"
                  label="المقرر الدراسي"
                  cols="12"
                  :add="false"
                  @update:model-value="onSemesterSubjectChange"
                />
              </template>

              <!-- Institute Fields -->
              <template v-if="form.institution_type === 'institute'">
                <auto-list
                  v-model="form.instituteFieldId"
                  name="InstituteField"
                  label="المجال المهني"
                  cols="12"
                  :add="false"
                  @update:model-value="onInstituteFieldChange"
                />

                <auto-list
                  v-model="form.instituteEducationSystemId"
                  name="InstituteEducationSystem"
                  label="نظام التعليم"
                  cols="12"
                  :add="false"
                  @update:model-value="onInstituteEducationSystemChange"
                />

                <auto-list
                  v-model="form.instituteSpecializationId"
                  name="InstituteSpecialization"
                  :param="instituteSpecParam"
                  label="التخصص المهني"
                  cols="12"
                  :add="false"
                  :disabled="!form.instituteFieldId && !form.instituteEducationSystemId"
                  @update:model-value="onInstituteSpecializationChange"
                />

                <auto-list
                  v-model="form.instituteCurriculumId"
                  name="InstituteCurriculum"
                  :param="form.instituteSpecializationId"
                  label="الخطة الدراسية"
                  cols="12"
                  :add="false"
                  :disabled="!form.instituteSpecializationId"
                  @update:model-value="onInstituteCurriculumChange"
                />

                <auto-list
                  v-model="form.instituteSubjectId"
                  name="InstituteSubject"
                  :param="form.instituteCurriculumId"
                  label="المادة التدريبية"
                  cols="12"
                  :add="false"
                  :disabled="!form.instituteCurriculumId"
                  @update:model-value="onInstituteSubjectChange"
                />
              </template>

              <!-- Common Unit and Lesson -->
              <auto-list
                :key="`unit-${form.institution_type}-${sectorSwitchKey}`"
                v-model="form.unitId"
                name="UnitBySubject"
                :param="formUnitParam"
                :label="form.institution_type === 'university' ? 'موضوع المقرر' : (form.institution_type === 'institute' ? 'الوحدة التدريبية' : 'الوحدة الدراسية')"
                cols="12"
                :add="false"
                :disabled="form.institution_type === 'university' ? !form.semesterSubjectId : (form.institution_type === 'institute' ? !form.instituteSubjectId : !form.subjectId)"
                @update:model-value="onUnitChange"
              />

              <auto-list
                :key="`lesson-${form.institution_type}-${sectorSwitchKey}`"
                v-model="form.lessonId"
                name="LessonByUnit"
                :param="formLessonParam"
                :label="form.institution_type === 'university' ? 'المحاضرة' : (form.institution_type === 'institute' ? 'الدرس العملي' : 'الدرس')"
                cols="12"
                :add="false"
                :disabled="!form.unitId"
              />
            </v-form>
          </div>

          <!-- Subtle instructions footer -->
          <div class="mt-4 pt-3 border-t text-caption text-medium-emphasis">
            <div class="font-weight-bold mb-1 text-high-emphasis">ملاحظة:</div>
            يدعم الاستيراد الأسئلة الموضوعية (اختيار واحد، خيارات متعددة، صح وخطأ) والأسئلة المقالية.
          </div>
        </v-card>
      </v-col>

      <!-- Main Area: File Dropzone & Table Preview -->
      <v-col cols="12" md="8" lg="8">
        <v-card rounded="xl" variant="outlined" class="pa-5 h-100 d-flex flex-column justify-space-between bg-surface border">
          <div>
            <!-- Compact Top Action Bar: Download Excel Template directly above Dropzone -->
            <div class="d-flex align-center justify-space-between flex-wrap gap-2 pb-3 mb-4 border-b">
              <div class="d-flex align-center gap-2">
                <v-icon color="primary" size="20">mdi-file-excel-outline</v-icon>
                <span class="text-subtitle-2 font-weight-black">ملف استيراد الأسئلة</span>
              </div>
              <custom-btn
                type="show"
                icon="mdi-download"
                label="تحميل نموذج الإكسل المعتمد"
                color="primary"
                variant="tonal"
                class="font-weight-bold px-4"
                :click="downloadTemplate"
              />
            </div>

            <!-- Persistent File Input & Local File Error Alert -->
            <input
              type="file"
              ref="fileInput"
              accept=".xlsx,.xls,.csv"
              class="d-none"
              @change="onFileChange"
            />
            <v-alert
              v-if="localFileError"
              type="error"
              variant="tonal"
              density="compact"
              closable
              rounded="xl"
              class="mb-4 text-caption font-weight-bold"
              @click:close="localFileError = ''"
            >
              {{ localFileError }}
            </v-alert>

            <!-- Dropzone (if no file loaded) -->
            <div
              v-if="!parsedPreview || parsedPreview.total === 0"
              class="upload-dropzone pa-8 rounded-xl text-center d-flex flex-column align-center justify-center mb-4"
              :class="{ 'is-dragover': isDragover }"
              @dragover.prevent="isDragover = true"
              @dragleave.prevent="isDragover = false"
              @drop.prevent="onDrop"
              @click="triggerFileInput"
            >
              <v-icon size="48" color="primary" class="mb-3">mdi-file-excel-outline</v-icon>
              <h4 class="text-subtitle-1 font-weight-bold mb-1">انقر لاختيار ملف الإكسل أو اسحبه هنا</h4>
              <p class="text-caption text-medium-emphasis mb-3">الملفات المدعومة: XLSX, XLS, CSV</p>
              <custom-btn
                type="show"
                label="تصفح الملفات"
                icon="mdi-upload"
                color="primary"
                variant="outlined"
                class="font-weight-bold"
              />
            </div>

            <!-- Loaded File Header Info Bar -->
            <div v-if="selectedFile" class="file-info-bar d-flex align-center justify-space-between pa-3 rounded-lg mb-4 border">
              <div class="d-flex align-center gap-3">
                <v-icon color="success" size="24">mdi-file-excel</v-icon>
                <div>
                  <bdi dir="ltr" class="font-weight-bold text-body-2">{{ selectedFile.name }}</bdi>
                  <span class="text-caption text-medium-emphasis ms-2">({{ formatBytes(selectedFile.size) }})</span>
                </div>
              </div>
              <div class="d-flex align-center gap-2">
                <custom-btn
                  type="show"
                  label="إعادة قراءة الملف"
                  icon="mdi-refresh"
                  variant="text"
                  :click="reparseFile"
                />
                <custom-btn
                  type="show"
                  label="تغيير الملف"
                  icon="mdi-close"
                  color="error"
                  variant="text"
                  :click="removeFile"
                />
              </div>
            </div>

            <!-- Table & Summary Section -->
            <div v-if="parsedPreview && parsedPreview.total > 0">
              <!-- Summary Bar (Official, Clean Style) -->
              <div class="d-flex align-center justify-space-between flex-wrap gap-3 pb-3 mb-3 border-b">
                <div class="d-flex align-center gap-3">
                  <span class="text-subtitle-2 font-weight-bold">معاينة وتجهيز الأسئلة</span>
                  <span class="text-caption text-medium-emphasis">
                    (إجمالي: {{ parsedPreview.total }} | جاهزة: <span class="text-success font-weight-bold">{{ parsedPreview.validCount }}</span> | تحتاج إكمال: <span :class="parsedPreview.errorCount > 0 ? 'text-error font-weight-bold' : 'text-medium-emphasis'">{{ parsedPreview.errorCount }}</span>)
                  </span>
                </div>

                <!-- Filters & Quick Actions -->
                <div class="d-flex align-center gap-2 flex-wrap">
                  <v-btn-toggle v-model="previewFilter" mandatory density="compact" variant="outlined" rounded="lg">
                    <v-btn value="all" size="small" class="text-caption">الكل ({{ parsedPreview.total }})</v-btn>
                    <v-btn value="valid" size="small" class="text-caption" color="success">السليمة ({{ parsedPreview.validCount }})</v-btn>
                    <v-btn value="error" size="small" class="text-caption" color="error">تحتاج إكمال ({{ parsedPreview.errorCount }})</v-btn>
                  </v-btn-toggle>

                  <custom-btn
                    type="show"
                    label="استبعاد الأسئلة غير المكتملة"
                    icon="mdi-filter-minus-outline"
                    color="warning"
                    variant="tonal"
                    v-if="parsedPreview.errorCount > 0"
                    class="text-caption font-weight-bold"
                    :click="excludeInvalidRows"
                  />

                  <custom-btn
                    type="show"
                    label="إضافة سؤال"
                    icon="mdi-plus"
                    variant="outlined"
                    class="text-caption"
                    :click="addNewRow"
                  />
                </div>
              </div>

              <!-- Unified Core Data Table (Search, Sort, Column Visibility, Pagination, Horizontal Scroll) -->
              <div class="rounded-lg border overflow-hidden">
                <custom-data-table
                  ref="previewTableRef"
                  :headers="previewTableHeaders"
                  :items="previewTableItems"
                  :getData="getPreviewTableData"
                  :pagination="true"
                  :customLoading="validatingCurriculum"
                  class="bg-transparent"
                  :hasFilter="false"
                  :log="false"
                  :restore="false"
                  :showSelect="false"
                  :numbering="false"
                  :editItem="false"
                  :actionList="(item) => [
                    { title_ar: 'تعديل السؤال', title_en: 'Edit Question', click: () => openEditDialog(item) },
                    { title_ar: 'حذف السؤال', title_en: 'Delete Question', click: () => requestDeleteRow(item) },
                  ]"
                >
                  <template v-slot:item-slot="{ item, key }">
                    <template v-if="key === 'rowNum'">
                      <span class="font-mono font-weight-bold text-medium-emphasis">{{ item.rowNum }}</span>
                    </template>
                    <template v-else-if="key === 'type'">
                      <span class="text-caption font-weight-medium">{{ getTypeText(item.type) }}</span>
                    </template>
                    <template v-else-if="key === 'text'">
                      <div class="text-truncate text-caption" style="max-width: 260px;" :title="item.text">
                        <span v-if="!item.text" class="text-error font-weight-bold">• نص السؤال فارغ</span>
                        <span v-else>{{ item.text }}</span>
                      </div>
                    </template>
                    <template v-else-if="key === 'opt1' || key === 'opt2'">
                      <span v-if="!needsOptions(item.type)" class="text-medium-emphasis text-caption">—</span>
                      <div v-else class="text-truncate text-caption" style="max-width: 130px;" :title="item[key]">
                        <span v-if="!item[key]" class="text-error">• فارغ</span>
                        <span v-else>{{ item[key] }}</span>
                      </div>
                    </template>
                    <template v-else-if="key === 'opt3' || key === 'opt4'">
                      <span v-if="!needsOptions(item.type)" class="text-medium-emphasis text-caption">—</span>
                      <div v-else class="text-truncate text-caption" style="max-width: 130px;" :title="item[key]">
                        {{ item[key] || '' }}
                      </div>
                    </template>
                    <template v-else-if="key === 'answer'">
                      <div class="text-truncate text-caption" style="max-width: 160px;" :title="item.answer">
                        <span v-if="!item.answer" class="text-error font-weight-bold">• غير محددة</span>
                        <bdi v-else dir="ltr" class="font-weight-medium">{{ formatDisplayAnswer(item) }}</bdi>
                      </div>
                    </template>
                    <template v-else-if="key === 'unit'">
                      <div class="text-truncate text-caption" style="max-width: 180px;" :title="item.unit || item.resolvedUnitName || ''" :class="item.curriculumErrors?.includes('unit_not_found') ? 'text-error font-weight-bold' : (item.unit ? '' : 'text-medium-emphasis')">
                        {{ item.unit || item.resolvedUnitName || '—' }}
                      </div>
                    </template>
                    <template v-else-if="key === 'lesson'">
                      <div class="text-truncate text-caption" style="max-width: 200px;" :title="item.lesson || item.resolvedLessonName || ''" :class="(item.curriculumErrors || []).some(c => c.startsWith('lesson_')) ? 'text-error font-weight-bold' : (item.lesson ? '' : 'text-medium-emphasis')">
                        {{ item.lesson || item.resolvedLessonName || '—' }}
                      </div>
                    </template>
                    <template v-else-if="key === 'objective'">
                      <div class="text-truncate text-caption" style="max-width: 160px;" :title="item.objective || item.resolvedObjectiveLabel || ''" :class="item.curriculumErrors?.includes('objective_not_found') ? 'text-error font-weight-bold' : 'text-medium-emphasis'">
                        {{ item.objective || item.resolvedObjectiveLabel || '—' }}
                      </div>
                    </template>
                    <template v-else-if="key === 'status'">
                      <span v-if="item.errors.length === 0" class="status-badge status-valid">سليم</span>
                      <span v-else class="status-badge status-invalid" :title="item.errors.map(e => errorLabel(e)).join(', ')">ناقص</span>
                    </template>
                    <template v-else-if="key === 'actions'">
                      <div class="d-flex align-center justify-center gap-1">
                        <custom-btn
                          type="show"
                          :isIcon="true"
                          label="تعديل السؤال"
                          icon="mdi-pencil-outline"
                          color="primary"
                          variant="text"
                          title="تعديل السؤال"
                          :click="() => openEditDialog(item)"
                        />
                        <custom-btn
                          type="show"
                          :isIcon="true"
                          label="حذف السؤال"
                          icon="mdi-delete-outline"
                          color="error"
                          variant="text"
                          title="حذف السؤال"
                          :click="() => requestDeleteRow(item)"
                        />
                      </div>
                    </template>
                    <template v-else>
                      <span class="text-caption">{{ item[key] ?? '—' }}</span>
                    </template>
                  </template>
                </custom-data-table>
              </div>
              <div v-if="curriculumValidationErrors.length > 0" class="mt-3 pa-3 rounded-lg border text-caption text-error" style="background: rgba(239,68,68,0.08); border-color: rgba(239,68,68,0.35) !important;">
                <div class="font-weight-bold mb-1">تنبيهات التحقق من الوحدات والدروس ({{ curriculumValidationErrors.length }}):</div>
                <div v-for="(ce, cIdx) in curriculumValidationErrors.slice(0, 5)" :key="cIdx">• {{ ce.message }}</div>
                <div v-if="curriculumValidationErrors.length > 5">... و {{ curriculumValidationErrors.length - 5 }} ملاحظات أخرى</div>
              </div>
            </div>
          </div>

          <!-- Bottom Actions Bar -->
          <div class="mt-5 pt-4 border-t d-flex align-center justify-space-between flex-wrap gap-3">
            <div class="text-caption text-medium-emphasis">
              <span v-if="!isHierarchyValid">يرجى تحديد المادة والوحدة والدرس للمتابعة</span>
              <span v-else-if="!parsedPreview || parsedPreview.total === 0">يرجى رفع ملف الأسئلة لمعاينته</span>
              <span v-else-if="parsedPreview.errorCount > 0" class="text-error font-weight-medium">
                توجد أسئلة غير مكتملة، يرجى تعديلها مباشرة في الجدول بالضغط على أيقونة التعديل (✏️) أو النقر على "استبعاد الأسئلة غير المكتملة".
              </span>
              <span v-else class="text-success font-weight-medium">
                جميع الأسئلة جاهزة للاستيراد ({{ parsedPreview.validCount }} سؤال)
              </span>
            </div>

            <div class="d-flex align-center gap-2">
              <custom-btn
                v-if="parsedPreview && parsedPreview.errorCount > 0 && parsedPreview.validCount > 0"
                label="استيراد الأسئلة السليمة فقط"
                icon="mdi-upload-outline"
                color="indigo"
                variant="tonal"
                class="font-weight-bold px-4"
                :disabled="!isHierarchyValid"
                :loading="isSubmitting"
                :click="() => submitImport(true)"
              />

              <custom-btn
                type="add"
                :label="`بدء استيراد الأسئلة (${parsedPreview ? parsedPreview.validCount : 0})`"
                icon="mdi-upload"
                color="primary"
                class="font-weight-bold px-7"
                :disabled="!isValidToSubmit"
                :loading="isSubmitting"
                :click="() => submitImport(false)"
              />
            </div>
          </div>
        </v-card>
      </v-col>
    </v-row>
      </div>
    </div>

    <QuestionImportEditDialog
      v-model="editDialogOpen"
      :row="editingRow"
      @save="handleSaveEditedRow"
    />

    <delete-dialog
      v-model="deleteDialogOpen"
      title="تأكيد حذف السؤال"
      :message="deleteDialogMessage"
      @confirm-delete="confirmDeleteRow"
    />
  </div>
</template>

<script>
import * as XLSX from "xlsx";
import { bankService } from "@/services/bankService";
import ReadyModelsImportPanel from "./components/ReadyModelsImportPanel.vue";
import QuestionImportEditDialog from "./components/QuestionImportEditDialog.vue";
import {
  downloadUniversalQuestionsTemplate,
  getImportErrorLabel,
  getImportTypeText,
  parseQuestionImportSheet,
} from "./utils/questionImportHelpers";

export default {
  name: "QuestionImportView",
  components: {
    ReadyModelsImportPanel,
    QuestionImportEditDialog,
  },

  watch: {
    "$route.query": {
      deep: true,
      handler(q) {
        this.importTabMode = q?.mode === "ready-models" ? "ready-models" : "bank";
        this.appendExamId = q?.examId || null;
        this.appendExamTitle = q?.examTitle || "";
      },
    },
    editDialogOpen(open) {
      if (!open) {
        this.editingUid = null;
        this.editingRow = null;
      }
    },
    previewFilter() {
      this.previewPage = 1;
    },
    selectedSubjectPk() {
      if (this.parsedPreview?.rows?.length) this.validateCurriculumLive();
    },
    "form.lessonId"() {
      if (this.parsedPreview?.rows?.length) this.validateCurriculumLive();
    },
  },

  data() {
    return {
      importTabMode: this.$route?.query?.mode === "ready-models" ? "ready-models" : "bank",
      appendExamId: this.$route?.query?.examId || null,
      appendExamTitle: this.$route?.query?.examTitle || "",
      isSubmitting: false,
      sectorSwitchKey: 0,

      // Context Form
      form: {
        institution_type: "school",
        stageId: null,
        classTrackId: null,
        subjectId: null,
        semesterId: null,
        collegeId: null,
        departmentId: null,
        specializationId: null,
        semesterSubjectId: null,
        instituteFieldId: null,
        instituteEducationSystemId: null,
        instituteSpecializationId: null,
        instituteCurriculumId: null,
        instituteSubjectId: null,
        unitId: null,
        lessonId: null,
      },

      // File & Preview
      isDragover: false,
      selectedFile: null,
      selectedFileHandle: null,
      localFileError: "",
      parsedPreview: null,
      previewFilter: "all", // 'all' | 'valid' | 'error'
      previewPage: 1,
      previewPageSize: 10,
      previewSearch: "",
      validatingCurriculum: false,
      curriculumValidationErrors: [],

      previewTableHeaders: [
        { title: "#", key: "rowNum", width: "54px", align: "center", sortable: false },
        { title: "نوع السؤال", key: "type", minWidth: "120px" },
        { title: "نص السؤال", key: "text", minWidth: "240px" },
        { title: "الخيار 1", key: "opt1", minWidth: "120px" },
        { title: "الخيار 2", key: "opt2", minWidth: "120px" },
        { title: "الخيار 3", key: "opt3", minWidth: "120px" },
        { title: "الخيار 4", key: "opt4", minWidth: "120px" },
        { title: "الإجابة الصحيحة", key: "answer", minWidth: "140px" },
        { title: "الدرجة", key: "mark", width: "75px", align: "center" },
        { title: "الصعوبة", key: "difficulty", width: "85px", align: "center" },
        { title: "بلوم", key: "bloom", width: "85px", align: "center" },
        { title: "الزمن (د)", key: "time", width: "80px", align: "center" },
        { title: "الوحدة", key: "unit", minWidth: "170px" },
        { title: "الدرس", key: "lesson", minWidth: "190px" },
        { title: "هدف الدرس", key: "objective", minWidth: "150px" },
        { title: "الحالة", key: "status", width: "85px", align: "center", sortable: false },
      ],

      // Row Edit Dialog State
      editDialogOpen: false,
      editingRow: null,
      editingUid: null,
      deleteDialogOpen: false,
      pendingDeleteRow: null,
    };
  },

  computed: {
    instituteSpecParam() {
      const p = {};
      if (this.form.instituteFieldId) p.field = this.form.instituteFieldId;
      if (this.form.instituteEducationSystemId) p.education_system = this.form.instituteEducationSystemId;
      return Object.keys(p).length ? p : null;
    },

    schoolSubjectParam() {
      if (this.form.classTrackId) return { class_track: this.form.classTrackId };
      if (this.form.stageId) return { stage: this.form.stageId };
      return null;
    },

    formUnitParam() {
      if (this.form.institution_type === "university") {
        return this.form.semesterSubjectId ? { semester_subject: this.form.semesterSubjectId } : null;
      }
      if (this.form.institution_type === "institute") {
        return this.form.instituteSubjectId ? { institute_subject: this.form.instituteSubjectId } : null;
      }
      if (!this.form.subjectId) return null;
      const p = { school_subject: this.form.subjectId, subject: this.form.subjectId };
      if (this.form.classTrackId) p.class_track = this.form.classTrackId;
      if (this.form.semesterId) p.semester = this.form.semesterId;
      return p;
    },

    formLessonParam() {
      if (!this.form.unitId) return null;
      return { unit: this.form.unitId, institution_type: this.form.institution_type || "school" };
    },

    selectedSubjectPk() {
      if (this.form.institution_type === "university") return this.form.semesterSubjectId || null;
      if (this.form.institution_type === "institute") return this.form.instituteSubjectId || null;
      return this.form.subjectId || null;
    },

    allRowsHaveExcelLesson() {
      if (!this.parsedPreview?.rows?.length) return false;
      return this.parsedPreview.rows.every((r) => Boolean((r.lesson || "").trim()));
    },

    isHierarchyValid() {
      if (!this.selectedSubjectPk) return false;
      return Boolean(this.form.lessonId || this.allRowsHaveExcelLesson);
    },

    isValidToSubmit() {
      const hasValid = this.parsedPreview && this.parsedPreview.validCount > 0;
      const noErrors = this.parsedPreview ? this.parsedPreview.errorCount === 0 : false;
      return !!(this.isHierarchyValid && hasValid && noErrors && !this.editingUid && !this.validatingCurriculum);
    },

    filteredPreviewRows() {
      if (!this.parsedPreview || !this.parsedPreview.rows) return [];
      let rows = this.parsedPreview.rows;
      if (this.previewFilter === "valid") rows = rows.filter((r) => r.errors.length === 0);
      else if (this.previewFilter === "error") rows = rows.filter((r) => r.errors.length > 0);
      const q = (this.previewSearch || "").trim().toLowerCase();
      if (q) {
        rows = rows.filter((r) =>
          [r.text, r.opt1, r.opt2, r.opt3, r.opt4, r.answer, r.unit, r.lesson, r.objective, this.getTypeText(r.type)]
            .some((v) => String(v || "").toLowerCase().includes(q))
        );
      }
      return rows;
    },

    previewTotalPages() {
      return Math.max(1, Math.ceil(this.filteredPreviewRows.length / Math.max(1, this.previewPageSize)));
    },

    previewTableItems() {
      const all = this.filteredPreviewRows;
      const perPage = Math.max(1, Number(this.previewPageSize) || 10);
      const numPages = Math.max(1, Math.ceil(all.length / perPage));
      const currentPage = Math.min(Math.max(1, Number(this.previewPage) || 1), numPages);
      const start = (currentPage - 1) * perPage;
      return {
        results: all.slice(start, start + perPage),
        count: all.length,
        pagination: {
          count: all.length,
          total: all.length,
          num_pages: numPages,
          current_page: currentPage,
          page_size: perPage,
        },
      };
    },

    deleteDialogMessage() {
      if (!this.pendingDeleteRow) return "هل أنت متأكد من حذف هذا السؤال من قائمة المعاينة؟";
      const snippet = (this.pendingDeleteRow.text || "").trim().slice(0, 70);
      return snippet
        ? `هل أنت متأكد من حذف السؤال رقم (${this.pendingDeleteRow.rowNum}): «${snippet}${this.pendingDeleteRow.text.length > 70 ? "..." : ""}»؟`
        : `هل أنت متأكد من حذف السؤال رقم (${this.pendingDeleteRow.rowNum}) من قائمة المعاينة؟`;
    },
  },

  methods: {
    // === CASCADE HANDLERS ===
    onInstitutionTypeToggle() {
      this.form.stageId = null;
      this.form.classTrackId = null;
      this.form.subjectId = null;
      this.form.semesterId = null;
      this.form.collegeId = null;
      this.form.departmentId = null;
      this.form.specializationId = null;
      this.form.semesterSubjectId = null;
      this.form.instituteFieldId = null;
      this.form.instituteEducationSystemId = null;
      this.form.instituteSpecializationId = null;
      this.form.instituteCurriculumId = null;
      this.form.instituteSubjectId = null;
      this.form.unitId = null;
      this.form.lessonId = null;
      this.sectorSwitchKey += 1;
    },

    onStageChange() {
      this.form.classTrackId = null;
      this.form.subjectId = null;
      this.form.unitId = null;
      this.form.lessonId = null;
    },

    onClassTrackChange() {
      this.form.subjectId = null;
      this.form.unitId = null;
      this.form.lessonId = null;
    },

    onSubjectChange() {
      this.form.unitId = null;
      this.form.lessonId = null;
    },

    onCollegeChange() {
      this.form.departmentId = null;
      this.form.specializationId = null;
      this.form.semesterSubjectId = null;
      this.form.unitId = null;
      this.form.lessonId = null;
    },

    onSemesterSubjectChange() {
      this.form.unitId = null;
      this.form.lessonId = null;
    },

    onInstituteFieldChange() {
      this.form.instituteSpecializationId = null;
      this.form.instituteCurriculumId = null;
      this.form.instituteSubjectId = null;
      this.form.unitId = null;
      this.form.lessonId = null;
    },

    onInstituteEducationSystemChange() {
      this.form.instituteSpecializationId = null;
      this.form.instituteCurriculumId = null;
      this.form.instituteSubjectId = null;
      this.form.unitId = null;
      this.form.lessonId = null;
    },

    onInstituteSpecializationChange() {
      this.form.instituteCurriculumId = null;
      this.form.instituteSubjectId = null;
      this.form.unitId = null;
      this.form.lessonId = null;
    },

    onInstituteCurriculumChange() {
      this.form.instituteSubjectId = null;
      this.form.unitId = null;
      this.form.lessonId = null;
    },

    onInstituteSubjectChange() {
      this.form.unitId = null;
      this.form.lessonId = null;
    },

    onUnitChange() {
      this.form.lessonId = null;
    },

    // === FILE HANDLING ===
    async triggerFileInput() {
      this.localFileError = "";
      if (typeof window !== "undefined" && typeof window.showOpenFilePicker === "function") {
        try {
          const [handle] = await window.showOpenFilePicker({
            multiple: false,
            types: [
              {
                description: "Excel / CSV",
                accept: {
                  "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet": [".xlsx"],
                  "application/vnd.ms-excel": [".xls"],
                  "text/csv": [".csv"],
                },
              },
            ],
          });
          if (!handle) return;
          const file = await handle.getFile();
          const ext = (file.name || "").split(".").pop().toLowerCase();
          if (!["xlsx", "xls", "csv"].includes(ext)) {
            this.localFileError = "نوع الملف غير مدعوم في استيراد بنك الأسئلة. يرجى اختيار ملف إكسل (.xlsx / .xls) أو CSV.";
            return;
          }
          this.selectedFileHandle = handle;
          this.selectedFile = file;
          await this.parsePreviewFile(file);
          return;
        } catch (err) {
          if (err && err.name === "AbortError") return;
          // Fall back cleanly to classic <input type="file"> when native picker is unavailable
        }
      }
      if (this.$refs.fileInput) {
        this.$refs.fileInput.value = "";
        this.$refs.fileInput.click();
      }
    },

    onFileChange(event) {
      this.localFileError = "";
      this.selectedFileHandle = null;
      const files = event.target.files;
      if (files && files.length > 0) {
        const file = files[0];
        const ext = (file.name || "").split(".").pop().toLowerCase();
        if (!["xlsx", "xls", "csv"].includes(ext)) {
          if (this.$refs.fileInput) this.$refs.fileInput.value = "";
          this.localFileError = "نوع الملف غير مدعوم في استيراد بنك الأسئلة. يرجى اختيار ملف إكسل (.xlsx / .xls) أو CSV.";
          return;
        }
        this.selectedFile = file;
        this.parsePreviewFile(this.selectedFile);
      }
    },

    async onDrop(event) {
      this.isDragover = false;
      this.localFileError = "";
      this.selectedFileHandle = null;
      const item = event.dataTransfer?.items?.[0];
      if (item && typeof item.getAsFileSystemHandle === "function") {
        try {
          const handle = await item.getAsFileSystemHandle();
          if (handle && handle.kind === "file") {
            const file = await handle.getFile();
            const ext = (file.name || "").split(".").pop().toLowerCase();
            if (!["xlsx", "xls", "csv"].includes(ext)) {
              this.localFileError = "نوع الملف غير مدعوم في استيراد بنك الأسئلة. يرجى اختيار ملف إكسل (.xlsx / .xls) أو CSV.";
              return;
            }
            this.selectedFileHandle = handle;
            this.selectedFile = file;
            await this.parsePreviewFile(file);
            return;
          }
        } catch (err) {
          console.warn("getAsFileSystemHandle fallback:", err?.name || err);
        }
      }
      const files = event.dataTransfer.files;
      if (files && files.length > 0) {
        const file = files[0];
        const ext = (file.name || "").split(".").pop().toLowerCase();
        if (["xlsx", "xls", "csv"].includes(ext)) {
          this.selectedFile = file;
          this.parsePreviewFile(this.selectedFile);
        } else {
          this.localFileError = "نوع الملف غير مدعوم في استيراد بنك الأسئلة. يرجى اختيار ملف إكسل (.xlsx / .xls) أو CSV.";
        }
      }
    },

    removeFile() {
      this.selectedFile = null;
      this.selectedFileHandle = null;
      this.localFileError = "";
      this.parsedPreview = null;
      this.editingUid = null;
      if (this.$refs.fileInput) this.$refs.fileInput.value = "";
    },

    async reparseFile() {
      if (this.selectedFileHandle) {
        try {
          const freshFile = await this.selectedFileHandle.getFile();
          this.selectedFile = freshFile;
          await this.parsePreviewFile(freshFile);
          return;
        } catch (err) {
          console.error("Re-read handle error:", err);
          if (err?.name === "NotReadableError" || err?.name === "NotAllowedError") {
            this.$alert("warning", {
              title: "تعذر إعادة قراءة الملف تلقائياً",
              message: "تأكد من حفظ الملف وعدم وجود قفل عليه من Excel، أو أعد اختيار الملف المحدّث.",
            });
            return;
          }
        }
      }
      if (this.selectedFile) {
        await this.parsePreviewFile(this.selectedFile);
      }
    },

    formatBytes(bytes) {
      if (!bytes) return "0 B";
      const k = 1024;
      const sizes = ["B", "KB", "MB"];
      const i = Math.floor(Math.log(bytes) / Math.log(k));
      return (bytes / Math.pow(k, i)).toFixed(1) + " " + sizes[i];
    },

    formatDisplayAnswer(row) {
      if (row.type === "Multiple Choice") {
        return row.answer || "-";
      }
      return row.answer || "-";
    },

    // === TEMPLATE DOWNLOAD ===
    downloadTemplate() {
      downloadUniversalQuestionsTemplate();
    },

    // === PARSE EXCEL ===
    async parsePreviewFile(file) {
      if (!file) return;
      try {
        const data = await file.arrayBuffer();
        const workbook = XLSX.read(data, { type: "array" });
        const worksheet = workbook.Sheets[workbook.SheetNames[0]];
        const rawJson = XLSX.utils.sheet_to_json(worksheet, { header: 1 });
        if (!rawJson || rawJson.length < 2) {
          this.parsedPreview = null;
          this.$alert("errorData", { message: "الملف فارغ أو لا يحتوي على صفوف صالحة." });
          return;
        }
        const previewRows = parseQuestionImportSheet(rawJson);
        previewRows.forEach((rowObj) => this.validateRow(rowObj));
        this.previewPage = 1;
        this.syncParsedPreview(previewRows);
        await this.validateCurriculumLive();
      } catch (err) {
        console.error("Parse excel error:", err);
        if (err?.name === "NotReadableError") {
          this.$alert("warning", {
            title: "تم تعديل الملف على جهازك",
            message: "يرجى إعادة اختيار ملف الإكسل المحدّث ليتمكن المتصفح من قراءة التعديلات الجديدة.",
          });
          this.triggerFileInput();
          return;
        }
        this.$alert("errorData", { message: "حدث خطأ أثناء قراءة ملف الإكسل. يرجى مراجعة محتوى الملف." });
      }
    },

    validateRow(rowObj) {
      const errors = [];
      if (!rowObj.text || !rowObj.text.trim()) {
        errors.push("no_text");
      }
      if (this.needsOptions(rowObj.type)) {
        if (!rowObj.opt1 || !rowObj.opt2) {
          errors.push("missing_options");
        }
      }
      if (!rowObj.answer || !String(rowObj.answer).trim()) {
        errors.push("no_answer");
      }
      const numMark = Number(rowObj.mark);
      if (isNaN(numMark) || numMark <= 0) {
        errors.push("invalid_mark");
      }
      if (Array.isArray(rowObj.curriculumErrors) && rowObj.curriculumErrors.length) {
        errors.push(...rowObj.curriculumErrors);
      }
      rowObj.errors = errors;
      return errors.length === 0;
    },

    async validateCurriculumLive() {
      if (!this.parsedPreview?.rows?.length || !this.selectedSubjectPk) {
        this.curriculumValidationErrors = [];
        return;
      }
      const hasAnyCurr = this.parsedPreview.rows.some((r) => (r.unit || r.lesson || r.objective));
      if (!hasAnyCurr && this.form.lessonId) {
        this.curriculumValidationErrors = [];
        this.parsedPreview.rows.forEach((r) => { r.curriculumErrors = []; });
        this.syncParsedPreview(this.parsedPreview.rows);
        return;
      }
      this.validatingCurriculum = true;
      try {
        const res = await bankService.validateImportCurriculum({
          institution_type: this.form.institution_type || "school",
          subject_id: this.selectedSubjectPk,
          fk_lesson: this.form.lessonId || null,
          rows: this.parsedPreview.rows.map((r) => ({
            unit: r.unit || "",
            lesson: r.lesson || "",
            objective: r.objective || "",
          })),
        });
        this.curriculumValidationErrors = res?.errors || [];
        (res?.results || []).forEach((item) => {
          const row = this.parsedPreview.rows[item.row_index];
          if (!row) return;
          row.resolvedUnitName = item.unit_name || "";
          row.resolvedLessonName = item.lesson_name || "";
          row.resolvedObjectiveLabel = item.objective_label || "";
          row.curriculumErrors = item.errors || [];
        });
        this.syncParsedPreview(this.parsedPreview.rows);
      } catch (err) {
        console.warn("Curriculum validation failed:", err);
      } finally {
        this.validatingCurriculum = false;
      }
    },

    syncParsedPreview(rows) {
      let validCount = 0;
      let errorCount = 0;
      rows.forEach((r, idx) => {
        r.rowNum = idx + 1;
        this.validateRow(r);
        if (r.errors.length === 0) validCount++;
        else errorCount++;
      });

      this.parsedPreview = {
        total: rows.length,
        validCount: validCount,
        errorCount: errorCount,
        rows: rows,
      };
    },

    needsOptions(type) {
      return type === "Single Choice" || type === "Multiple Choice";
    },

    getTypeText(type) {
      return getImportTypeText(type);
    },

    errorLabel(code) {
      return getImportErrorLabel(code);
    },

    // === UNIFIED TABLE DATA ADAPTER ===
    async getPreviewTableData(tableParams = null) {
      if (tableParams?.params) {
        const p = tableParams.params;
        if (p.search !== undefined) {
          const next = String(p.search || "");
          if (next !== this.previewSearch) {
            this.previewSearch = next;
            this.previewPage = 1;
          }
        }
        if (p.page) this.previewPage = Number(p.page);
        const nextSize = p.page_size || p.perPage;
        if (nextSize) this.previewPageSize = Number(nextSize);
      }
      return this.previewTableItems;
    },

    // === ROW EDIT DIALOG ===
    openEditDialog(row) {
      this.editingRow = row;
      this.editingUid = row.uid;
      this.editDialogOpen = true;
    },

    handleSaveEditedRow(form) {
      const row = this.editingRow;
      if (!row) return;
      row.type = form.type;
      row.text = (form.text || "").trim();
      if (row.type === "True/False" || row.type === "Essay") {
        row.opt1 = "";
        row.opt2 = "";
        row.opt3 = "";
        row.opt4 = "";
      } else {
        row.opt1 = (form.opt1 || "").trim();
        row.opt2 = (form.opt2 || "").trim();
        row.opt3 = (form.opt3 || "").trim();
        row.opt4 = (form.opt4 || "").trim();
      }
      row.answer = row.type === "Multiple Choice"
        ? (form.multipleAnswers || []).slice().sort().join(", ")
        : String(form.answer || "").trim();
      row.mark = Number(form.mark) || 0;
      row.time = Math.max(1, parseInt(form.time, 10) || 1);
      row.difficulty = form.difficulty || "متوسط";
      row.bloom = form.bloom || "تطبيق";
      row.unit = (form.unit || "").trim();
      row.lesson = (form.lesson || "").trim();
      row.objective = (form.objective || "").trim();
      this.editingUid = null;
      this.editingRow = null;
      this.syncParsedPreview(this.parsedPreview.rows);
      this.validateCurriculumLive();
    },

    startInlineEdit(row) {
      this.openEditDialog(row);
    },

    requestDeleteRow(row) {
      this.pendingDeleteRow = row;
      this.deleteDialogOpen = true;
    },

    confirmDeleteRow() {
      const row = this.pendingDeleteRow;
      this.pendingDeleteRow = null;
      if (!row || !this.parsedPreview || !this.parsedPreview.rows) return;
      const filtered = this.parsedPreview.rows.filter((r) => r.uid !== row.uid);
      if (this.editingUid === row.uid) this.editingUid = null;
      this.syncParsedPreview(filtered);
      if (this.previewPage > this.previewTotalPages) {
        this.previewPage = this.previewTotalPages;
      }
      this.$alert("success", { message: "تم حذف السؤال من قائمة المعاينة." });
    },

    addNewRow() {
      const nextNum = (this.parsedPreview?.rows?.length || 0) + 1;
      const newRow = {
        uid: `row_${Date.now()}_new_${Math.random().toString(36).substring(2, 6)}`,
        rowNum: nextNum,
        text: "",
        type: "Single Choice",
        opt1: "",
        opt2: "",
        opt3: "",
        opt4: "",
        answer: "1",
        mark: 1,
        errors: [],
      };
      const rows = this.parsedPreview?.rows || [];
      rows.push(newRow);
      this.syncParsedPreview(rows);
      this.startInlineEdit(newRow);
    },

    excludeInvalidRows() {
      if (!this.parsedPreview || !this.parsedPreview.rows) return;
      const validOnly = this.parsedPreview.rows.filter((r) => r.errors.length === 0);
      const removed = this.parsedPreview.rows.length - validOnly.length;
      this.syncParsedPreview(validOnly);
      this.previewFilter = "all";
      if (this.editingUid) this.editingUid = null;
      this.$alert("success", { message: `تم استبعاد ${removed} أسئلة غير مكتملة.` });
    },

    // === SUBMIT IMPORT ===
    async submitImport(onlyValid = false) {
      if (!this.isHierarchyValid) {
        this.$alert("errorData", { message: "يرجى تحديد المادة والوحدة والدرس أولاً." });
        return;
      }
      if (!this.parsedPreview || this.parsedPreview.rows.length === 0) {
        this.$alert("errorData", { message: "لا توجد أسئلة للاستيراد." });
        return;
      }

      let questionsToImport = this.parsedPreview.rows;
      if (onlyValid || this.parsedPreview.errorCount > 0) {
        questionsToImport = questionsToImport.filter((r) => r.errors.length === 0);
      }

      if (questionsToImport.length === 0) {
        this.$alert("errorData", { message: "لا توجد أسئلة سليمة جاهزة للاستيراد. يرجى إكمال الأسئلة الناقصة أولاً." });
        return;
      }

      const formData = new FormData();
      if (this.selectedFile) {
        formData.append("file", this.selectedFile);
      }
      formData.append("institution_type", this.form.institution_type || "school");
      if (this.selectedSubjectPk) formData.append("subject_id", this.selectedSubjectPk);
      if (this.form.lessonId) formData.append("fk_lesson", this.form.lessonId);
      formData.append("questions", JSON.stringify(questionsToImport));

      this.isSubmitting = true;
      try {
        const res = await bankService.importExcelQuestions(formData);
        const count = res?.data?.data?.count || res?.data?.count || res?.count || questionsToImport.length;
        this.$alert("success", { message: `تم استيراد ${count} سؤالاً بنجاح إلى بنك الأسئلة!` });
        this.$navigateTo({ name: "question-bank", blank: false });
      } catch (err) {
        const resData = err?.response?.data;
        console.error("Import error:", resData || err?.message || err);
        const errMessage =
          resData?.details?.message ||
          resData?.details?.detail ||
          resData?.message ||
          resData?.error ||
          "حدث خطأ أثناء الاستيراد";
        this.$alert("errorData", { message: errMessage });
      } finally {
        this.isSubmitting = false;
      }
    },
  },
};
</script>

<style scoped src="./QuestionImportView.css"></style>
