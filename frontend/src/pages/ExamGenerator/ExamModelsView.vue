<template>
  <div class="exam-models-page">

      <!-- Exam Selector & Filters Card -->
      <filter-fields label="اختيار وتصفية الاختبار لعرض وإدارة نماذجه" class="main-card border-0 pa-5 rounded-2xl mb-6">
        <v-form ref="filterForm" class="w-100"><v-row dense class="align-center">
          <!-- Institution Type Selector (مدارس / جامعات / معاهد) -->
          <auto-list
            v-model="filterInstitutionType"
            name="LocalTextOption"
            :objects="institutionTypeOptions"
            cols="3"
            label="نوع المؤسسة التعليمية" :rules="[$required]"
            icon="domain"
            :add="false"
            @update:model-value="onInstitutionTypeChange"
          />

          <!-- الظهور مشروط باختيار نوع المؤسسة: مدارس أو جامعات أو معاهد -->
          <template v-if="filterInstitutionType">
            <!-- 🏫 School Filters -->
            <template v-if="filterInstitutionType === 'school'">
              <auto-list
                v-model="filterStage"
                name="Stage"
                placeholder="المرحلة الدراسية"
                cols="3"
                :add="false"
                @update:model-value="onStageChange"
              />
              <auto-list
                v-model="filterClassTrack"
                name="ClassTrackByStage"
                :param="filterStage"
                placeholder="الصف والمسار"
                cols="3"
                :add="false"
                :disabled="!filterStage"
                @update:model-value="() => { filterSubject = null; selectedExamId = null; }"
              />
              <auto-list
                v-model="filterSubject"
                name="SubjectByClassTrack"
                :param="filterClassTrack"
                placeholder="المادة الدراسية"
                cols="3"
                :add="false"
                :disabled="!filterClassTrack"
                @update:model-value="selectedExamId = null"
              />
            </template>

            <!-- 🎓 University Filters -->
            <template v-if="filterInstitutionType === 'university'">
              <auto-list
                v-model="filterCollege"
                name="College"
                placeholder="الكلية الجامعية"
                cols="3"
                :add="false"
                @update:model-value="onCollegeChange"
              />
              <auto-list
                v-model="filterDepartment"
                name="DepartmentByCollege"
                :param="filterCollege"
                placeholder="القسم الأكاديمي"
                cols="3"
                :add="false"
                :disabled="!filterCollege"
                @update:model-value="filterSpecialization = null"
              />
              <auto-list
                v-model="filterSpecialization"
                name="Specialization"
                :param="filterDepartment"
                placeholder="التخصص والبرنامج"
                cols="3"
                :add="false"
                :disabled="!filterDepartment"
              />
              <auto-list
                v-model="filterSemesterSubject"
                name="SemesterSubject"
                :param="filterSpecialization"
                placeholder="مقرر الفصل الجامعي"
                cols="3"
                :add="false"
                @update:model-value="selectedExamId = null"
              />
            </template>

            <!-- 🏢 Institute Filters -->
            <template v-if="filterInstitutionType === 'institute'">
              <auto-list
                v-model="filterInstituteField"
                name="InstituteField"
                placeholder="المجال المهني"
                cols="3"
                :add="false"
                @update:model-value="() => { filterInstituteEducationSystem = null; filterInstituteSpecialization = null; filterInstituteCurriculum = null; filterInstituteSubject = null; selectedExamId = null; }"
              />
              <auto-list
                v-model="filterInstituteEducationSystem"
                name="InstituteEducationSystem"
                :param="filterInstituteField"
                placeholder="نظام التعليم"
                cols="3"
                :add="false"
                :disabled="!filterInstituteField"
                @update:model-value="() => { filterInstituteSpecialization = null; filterInstituteCurriculum = null; filterInstituteSubject = null; selectedExamId = null; }"
              />
              <auto-list
                v-model="filterInstituteSpecialization"
                name="InstituteSpecialization"
                :param="filterInstituteSpecParam"
                placeholder="التخصص المهني"
                cols="3"
                :add="false"
                :disabled="!filterInstituteEducationSystem"
                @update:model-value="() => { filterInstituteCurriculum = null; filterInstituteSubject = null; selectedExamId = null; }"
              />
              <auto-list
                v-model="filterInstituteCurriculum"
                name="InstituteCurriculum"
                :param="filterInstituteSpecialization"
                placeholder="الخطة الدراسية"
                cols="3"
                :add="false"
                :disabled="!filterInstituteSpecialization"
                @update:model-value="() => { filterInstituteSubject = null; selectedExamId = null; }"
              />
              <auto-list
                v-model="filterInstituteSubject"
                name="InstituteSubject"
                :param="filterInstituteCurriculum"
                placeholder="المادة التدريبية"
                cols="3"
                :add="false"
                :disabled="!filterInstituteCurriculum"
                @update:model-value="selectedExamId = null"
              />
            </template>

            <!-- Exam Selector (visible always, disabled & empty until subject/course is selected) -->
            <auto-list
              v-model="selectedExamId"
              name="Exam"
              :param="canSelectExam ? examFilterParam : { __skip: true }"
              placeholder="اختر الاختبار لعرض وإدارة نماذجه" :rules="[$required]"
              cols="3"
              :add="false"
              :disabled="!canSelectExam"
            />
          </template>

          <!-- Filter Actions -->
          <v-col cols="auto" class="d-flex align-center gap-2">
            <custom-btn
              type="filter"
              label="فلترة"
              color="primary"
              class="font-weight-bold px-6 mb-6"
              :click="applyExamFilter"
            />
            <custom-btn
              icon="filter-off"
              label="الغاء فلترة"
              variant="tonal"
              color="error"
              class="font-weight-bold mb-6"
              :click="resetFilters"
            />
          </v-col>
        </v-row></v-form>
      </filter-fields>

      <!-- Linear Progress Indicator during fetch (Clean & Non-disruptive) -->
      <v-progress-linear
        v-if="loading"
        indeterminate
        color="primary"
        height="3"
        rounded
        class="mb-4"
      />

      <!-- Error Alert (If any, closable banner without destroying page) -->
      <v-alert
        v-if="error"
        type="error"
        variant="tonal"
        class="mb-6 rounded-2xl"
        closable
        @click:close="error = null"
      >
        {{ error }}
      </v-alert>

      <!-- Content Workspace -->
      <!-- State 0: Loading exam data for the first time or when switching -->
      <div v-if="loading && !exam" class="main-card pa-12 rounded-2xl text-center border-subtle">
        <v-progress-circular indeterminate color="primary" size="44" class="mb-3" />
        <div class="text-subtitle-2 font-weight-bold">جاري تحميل بيانات ونماذج الاختبار...</div>
        <div class="text-caption text-medium-emphasis">يرجى الانتظار لحظات لجلب النماذج والأسئلة</div>
      </div>

      <!-- State 1: No Exam Selected Yet -->
      <div v-else-if="!hasSelectedExam">
        <v-alert
          type="info"
          variant="tonal"
          density="compact"
          border="start"
          icon="mdi-information-outline"
          class="mb-4 rounded-xl text-body-2"
        >
          حدّد <strong>نوع المؤسسة التعليمية</strong> ومعايير الفلترة (المرحلة والصف والمادة) ثم اختر <strong>الاختبار</strong> واضغط <strong>«فلترة»</strong> لعرض وإدارة نماذجه.
        </v-alert>
        <div class="main-card rounded-2xl overflow-hidden">
          <custom-data-table
            :headers="[
              { title: 'رمز النموذج', key: 'versionCode', align: 'center', width: '130px' },
              { title: 'عنوان النموذج', key: 'title' },
              { title: 'عدد الأسئلة', key: 'questions_count', align: 'center', width: '130px' },
              { title: 'الحالة', key: 'status', align: 'center', width: '130px' },
            ]"
            :items="{ count: 0, results: [], pagination: {} }"
            :hasFilter="false"
            :log="false"
            :restore="false"
            :showSelect="false"
            :actions="false"
            class="bg-transparent"
          />
        </div>
      </div>

      <!-- State 2: Exam Selected but Has No Versions -->
      <div v-else-if="!exam.versions || exam.versions.length === 0" class="main-card pa-10 rounded-2xl text-center border-subtle">
        <v-avatar size="64" color="warning" variant="tonal" class="mb-4 rounded-2xl">
          <v-icon size="32">mdi-alert-circle-outline</v-icon>
        </v-avatar>
        <h3 class="text-h6 font-weight-black mb-1">لا توجد نماذج مضافة لهذا الاختبار بعد</h3>
        <p class="text-caption text-medium-emphasis mb-5">
          تم تسجيل بيانات الاختبار الأساسية ولكن لا توجد نماذج محفوظة حالياً.
        </p>
        <div class="d-flex justify-center gap-2 flex-wrap">
          <custom-btn
            type="show"
            label="استيراد نماذج جاهزة (Excel)"
            icon="mdi-file-excel-box"
            color="teal-darken-1"
            variant="flat"
            v-if="isImportedModels && !isApprovalLocked"
            class="font-weight-bold px-4 text-white"
            :click="goToAppendModels"
          />
          <custom-btn
            type="show"
            label="الانتقال لتوليد نماذج جديدة"
            icon="mdi-plus-circle"
            color="primary"
            variant="tonal"
            v-else
            class="font-weight-bold px-4"
            :click="() => { $router.push('/exams-create') }"
          />
        </div>
      </div>

      <!-- State 3: Active Exam Models Workspace -->
      <div v-else>
        <!-- Compact Active Exam Context Strip -->
        <div class="main-card pa-4 px-5 rounded-2xl mb-5 d-flex align-center justify-space-between flex-wrap gap-3">
          <div class="d-flex align-center gap-3 flex-wrap">
            <v-avatar size="40" color="primary" variant="tonal" rounded="lg">
              <v-icon size="22" color="primary">mdi-file-document-multiple-outline</v-icon>
            </v-avatar>
            <div>
              <div class="d-flex align-center gap-2 flex-wrap">
                <span class="text-subtitle-1 font-weight-black">{{ exam.title }}</span>
                <v-chip size="x-small" :color="exam.is_approved ? 'success' : 'warning'" variant="tonal" class="font-weight-bold">
                  {{ exam.is_approved ? 'معتمد ومجمّد' : 'مسودة' }}
                </v-chip>
                <v-chip v-if="exam.uniqueCode" size="x-small" color="secondary" variant="tonal" class="font-mono font-weight-bold">
                  {{ exam.uniqueCode }}
                </v-chip>
              </div>
              <div class="d-flex align-center gap-3 flex-wrap text-caption text-medium-emphasis mt-1">
                <span v-if="exam.subjectName">
                  <v-icon size="13" class="me-1">mdi-book-open-variant</v-icon>
                  المادة: <strong class="text-high-emphasis">{{ exam.subjectName }}</strong>
                </span>
                <span v-if="exam.classTrackName">
                  <v-icon size="13" class="me-1">mdi-school-outline</v-icon>
                  {{ exam.classTrackName }}
                </span>
                <span v-if="exam.yearName && exam.yearName !== '-'">
                  <v-icon size="13" class="me-1">mdi-calendar-range</v-icon>
                  {{ exam.yearName }}
                </span>
                <span>
                  <v-icon size="13" class="me-1">mdi-star-circle-outline</v-icon>
                  الدرجة الكلية: <strong class="text-high-emphasis">{{ examTotalMarksDisplay }}</strong>
                </span>
              </div>
            </div>
          </div>
          <div class="d-flex align-center gap-2">
            <v-chip size="small" color="primary" variant="tonal" class="font-weight-bold">
              {{ exam.versions?.length || 0 }} نموذج
            </v-chip>
            <v-chip size="small" color="info" variant="tonal" class="font-weight-bold">
              {{ questionsCountRangeText }} سؤال
            </v-chip>
          </div>
        </div>

        <!-- Hidden Replace Excel / ZIP Input -->
        <input
          ref="replaceFileInput"
          type="file"
          accept=".xlsx,.xls,.xlsm,.zip"
          style="display: none"
          @change="onReplaceFileSelected"
        />
        <!-- Hidden Replace Full Model Folder Input (Excel + Companion Images) -->
        <input
          ref="replaceFolderInput"
          type="file"
          webkitdirectory
          directory
          multiple
          style="display: none"
          @change="onReplaceFolderSelected"
        />

        <!-- Unified Models Table (Scales cleanly from 2 to 100+ models) -->
        <div class="main-card rounded-2xl overflow-hidden mb-6">
          <custom-data-table
            ref="modelsTableRef"
            :key="`models-tbl-${exam?.id || 'none'}`"
            :headers="modelsTableHeaders"
            :items="versionsTableItems"
            :getData="getVersionsTableData"
            :pagination="true"
            :customLoading="loading || replacingVersionId !== null"
            class="bg-transparent"
            :hasFilter="false"
            :log="false"
            :restore="false"
            :showSelect="false"
            :editItem="false"
            :actionList="(item) => getVersionActionList(item)"
          >
            <template v-if="!exam.is_approved" #header-actions>
              <div class="d-flex align-center gap-2 flex-wrap">
                <custom-btn
                  v-if="isImportedModels && !isApprovalLocked"
                  type="show"
                  label="إضافة نماذج"
                  icon="mdi-file-excel-box"
                  variant="outlined"
                  color="primary"
                  class="font-weight-bold"
                  :click="goToAppendModels"
                />
                <custom-btn
                  type="add"
                  :label="activeApprovalJob?.is_active ? `متابعة التسكين (${activeApprovalJob.progress_percent || 0}%)` : 'اعتماد وتسكين الطلاب'"
                  :icon="activeApprovalJob?.is_active ? 'mdi-progress-clock' : 'mdi-check-decagram'"
                  color="primary"
                  class="font-weight-bold"
                  :click="() => approveConfirmDialog = true"
                />
              </div>
            </template>
            <template v-slot:item-slot="{ item, key, index }">
              <template v-if="key === 'numbering'">
                <span class="font-mono text-caption text-medium-emphasis">
                  {{ ((versionsPage - 1) * versionsPerPage) + index + 1 }}
                </span>
              </template>
              <template v-else-if="key === 'versionCode'">
                <span
                  class="font-weight-black font-mono text-primary cursor-pointer"
                  @click="openPreviewModal(item)"
                >
                  {{ item.versionCode }}
                </span>
              </template>

              <template v-else-if="key === 'display_label'">
                <div class="cursor-pointer py-1 font-weight-medium text-body-2" @click="openPreviewModal(item)">
                  {{ item.display_label || `نموذج ${item.versionCode}` }}
                </div>
              </template>

              <template v-else-if="key === 'source_info'">
                <div v-if="isImportedModels" class="text-caption">
                  <div class="font-weight-medium text-truncate" style="max-width: 240px;" v-if="item.source_file_name" :title="item.source_file_name">
                    {{ item.source_file_name }}
                  </div>
                  <div
                    v-if="item.source_sheet_name && item.source_sheet_name !== item.display_label"
                    class="text-medium-emphasis"
                  >
                    الشيت: {{ item.source_sheet_name }}
                  </div>
                  <span v-if="!item.source_file_name && !item.source_sheet_name" class="text-medium-emphasis">—</span>
                </div>
                <div v-else>
                  <span class="text-caption text-medium-emphasis">
                    {{ item.difficulty_profile ? (item.difficulty_profile_display || difficultyLabel(item.difficulty_profile)) : 'متوازن' }}
                  </span>
                </div>
              </template>

              <template v-else-if="key === 'questions_count'">
                <span class="text-body-2 font-weight-medium">
                  {{ item.questions_count ?? (item.questions ? item.questions.length : 0) }} سؤال
                </span>
              </template>

              <template v-else-if="key === 'total_marks'">
                <span class="text-body-2 font-weight-medium">
                  {{ item.total_marks ?? calculateTotalScore(item) }} درجة
                </span>
              </template>

              <template v-else-if="key === 'key_status'">
                <v-chip
                  size="x-small"
                  :color="item.key_status === 'FROZEN' ? 'success' : undefined"
                  variant="tonal"
                  class="font-weight-bold"
                >
                  {{ item.key_status === 'FROZEN' ? 'معتمد' : 'مسودة' }}
                </v-chip>
              </template>
            </template>
          </custom-data-table>
        </div>

        <!-- Import Batches Audit Log & Safe Rollback (Ready-Made Excel Models Only) -->
        <div v-if="isImportedModels && exam.import_batches && exam.import_batches.length" class="main-card pa-5 rounded-2xl mb-8">
          <div class="d-flex align-center justify-space-between flex-wrap gap-2 mb-3">
            <div class="d-flex align-center gap-2">
              <v-icon color="medium-emphasis" size="20">mdi-history</v-icon>
              <h3 class="text-subtitle-2 font-weight-black mb-0">سجل دفعات الاستيراد</h3>
            </div>
            <span class="text-caption text-medium-emphasis">
              {{ activeApprovalJob?.is_active ? 'مقفل مؤقتاً أثناء تنفيذ الاعتماد والتسكين في الخلفية' : 'يمكن التراجع عن أي دفعة قبل اعتماد الاختبار' }}
            </span>
          </div>

          <custom-data-table
            :headers="importBatchesHeaders"
            :items="importBatchesTableItems"
            :getData="getImportBatchesTableData"
            :customLoading="loading || rollbackLoading"
            class="bg-transparent em-batches-table"
            :hasFilter="false"
            :log="false"
            :restore="false"
            :showSelect="false"
            :editItem="false"
            :actions="!isApprovalLocked"
            :actionList="(batch) => (!isApprovalLocked && batch.status === 'committed') ? [
              { title_ar: 'التراجع عن الدفعة', title_en: 'Rollback Batch', click: () => openRollbackBatchDialog(batch) }
            ] : []"
          >
            <template v-slot:item-slot="{ item, key, index }">
              <template v-if="key === 'numbering'">
                <span class="font-mono text-caption text-medium-emphasis">{{ index + 1 }}</span>
              </template>
              <template v-else-if="key === 'id'">
                <span class="font-weight-bold text-primary">الدفعة {{ item.batch_seq }}</span>
                <span class="text-caption font-mono text-medium-emphasis ms-1">(#{{ item.id }})</span>
              </template>
              <template v-else-if="key === 'created_at'">
                <span class="text-caption">{{ formatDateTime(item.created_at) }}</span>
              </template>
              <template v-else-if="key === 'uploaded_by_name'">
                <span class="text-body-2">{{ item.uploaded_by_name || item.uploaded_by || '—' }}</span>
              </template>
              <template v-else-if="key === 'import_mode'">
                <span class="text-caption">{{ item.import_mode_display || item.import_mode }}</span>
              </template>
              <template v-else-if="key === 'models_count'">
                <span class="font-weight-bold font-mono">{{ item.models_count }}</span>
              </template>
              <template v-else-if="key === 'total_questions_count'">
                <span class="font-mono">{{ item.total_questions_count }}</span>
              </template>
              <template v-else-if="key === 'status'">
                <v-chip
                  size="x-small"
                  :color="item.status === 'committed' ? 'success' : 'secondary'"
                  variant="tonal"
                  class="font-weight-bold"
                >
                  {{ item.status === 'committed' ? 'محفوظة' : 'تم التراجع' }}
                </v-chip>
              </template>
              <template v-else-if="key === 'actions'">
                <div class="d-flex align-center justify-center">
                  <custom-btn
                    v-if="!isApprovalLocked && item.status === 'committed'"
                    type="show"
                    label="تراجع"
                    icon="mdi-close"
                    color="error"
                    variant="outlined"
                    class="font-weight-bold px-3"
                    :loading="rollbackLoading"
                    :click="() => { openRollbackBatchDialog(item) }"
                  />
                  <span v-else class="text-caption text-medium-emphasis">—</span>
                </div>
              </template>
              <template v-else>{{ item[key] }}</template>
            </template>
          </custom-data-table>
        </div>
      </div>

    <!-- Model Preview Dialog (Compact Size + Full Top Model Boxes + Clean Sectioned Review) -->
    <CustomDialog
      v-model="previewDialog"
      width="860"
      height="80vh"
      :title="previewVersion ? `معاينة ${previewVersion.display_label || 'نموذج ' + previewVersion.versionCode}` : 'معاينة النموذج'"
      :subTitle="previewVersionSubtitle"
      :showClose="true"
    >
      <div v-if="previewVersion" class="preview-modal-shell pa-2">
        <!-- Single-Row Models Switcher Carousel (Small Squares + Left/Right Scroll Arrows) -->
        <div
          v-if="exam?.versions?.length"
          class="models-switcher-panel pa-2 px-3 mb-2 rounded-xl border-subtle flex-shrink-0"
        >
          <div class="d-flex align-center justify-space-between gap-2 mb-1">
            <div class="d-flex align-center gap-1">
              <v-icon size="15" color="primary">mdi-view-sequential-outline</v-icon>
              <span class="text-caption font-weight-black">
                نماذج الاختبار ({{ exam.versions.length }})
              </span>
            </div>
            <span class="text-caption text-medium-emphasis">
              مرّر بالأسهم واختر النموذج للانتقال المباشر
            </span>
          </div>

          <div class="models-carousel-row">
            <!-- Right Scroll Arrow (Towards start PAT01 in RTL) -->
            <v-btn
              icon="mdi-chevron-right"
              size="x-small"
              variant="tonal"
              color="primary"
              class="models-arrow-btn flex-shrink-0"
              :disabled="!canScrollModelsRight"
              title="تمرير لليمين"
              @click="scrollModelsStrip('right')"
            />

            <!-- Single-Row Horizontally Scrollable Strip -->
            <div
              ref="modelsStripRef"
              class="models-strip-track"
              @scroll.passive="updateModelsScrollState"
              @wheel.prevent="onModelsStripWheel"
            >
              <button
                v-for="(ver, vIdx) in exam.versions"
                :key="ver.id || vIdx"
                type="button"
                class="model-tile-box"
                :class="{ 'is-active': vIdx === previewVersionIdx }"
                :title="`${ver.display_label || 'نموذج ' + ver.versionCode} — ${ver.questions_count ?? (ver.questions ? ver.questions.length : 0)} سؤالاً`"
                @click="selectPreviewVersion(vIdx)"
              >
                <div class="d-flex align-center justify-space-between w-100 gap-1">
                  <span class="model-tile-code font-mono">
                    {{ ver.versionCode || (vIdx + 1) }}
                  </span>
                  <v-icon
                    v-if="ver.key_status === 'FROZEN'"
                    size="12"
                    :color="vIdx === previewVersionIdx ? 'primary' : 'success'"
                  >
                    mdi-check-decagram
                  </v-icon>
                </div>
                <span class="model-tile-label text-truncate">
                  {{ getModelBoxLabel(ver, vIdx) }}
                </span>
              </button>
            </div>

            <!-- Left Scroll Arrow (Towards later models PAT25 in RTL) -->
            <v-btn
              icon="mdi-chevron-left"
              size="x-small"
              variant="tonal"
              color="primary"
              class="models-arrow-btn flex-shrink-0"
              :disabled="!canScrollModelsLeft"
              title="تمرير لليسار"
              @click="scrollModelsStrip('left')"
            />
          </div>
        </div>

        <!-- Compact Single-Row Preview Toolbar -->
        <div class="preview-toolbar-card pa-2 px-3 mb-2 rounded-xl border-subtle flex-shrink-0">
          <div class="d-flex flex-wrap align-center justify-space-between gap-2">
            <!-- Summary Chips + Quick Section Filter Pills -->
            <div class="d-flex align-center gap-2 flex-wrap">
              <v-chip size="x-small" color="secondary" variant="tonal" class="font-weight-bold">
                {{ previewVersion.questions_count ?? (previewVersion.questions ? previewVersion.questions.length : 0) }} سؤالاً
              </v-chip>
              <v-chip size="x-small" color="success" variant="tonal" class="font-weight-bold">
                {{ previewVersion.total_marks ?? calculateTotalScore(previewVersion) }} درجة
              </v-chip>

              <div class="preview-filter-pills pa-1 rounded-lg">
                <button
                  type="button"
                  class="preview-filter-pill"
                  :class="{ 'is-active': previewTypeFilter === 'all' }"
                  @click="previewTypeFilter = 'all'"
                >
                  الكل ({{ previewStats.total }})
                </button>
                <button
                  v-if="previewStats.tf > 0"
                  type="button"
                  class="preview-filter-pill"
                  :class="{ 'is-active': previewTypeFilter === 'tf' }"
                  @click="previewTypeFilter = 'tf'"
                >
                  صواب وخطأ ({{ previewStats.tf }})
                </button>
                <button
                  v-if="previewStats.mcq > 0"
                  type="button"
                  class="preview-filter-pill"
                  :class="{ 'is-active': previewTypeFilter === 'mcq' }"
                  @click="previewTypeFilter = 'mcq'"
                >
                  اختيار متعدد ({{ previewStats.mcq }})
                </button>
              </div>
            </div>

            <!-- Compact Search + Answer Key Toggle -->
            <div class="d-flex align-center gap-2 flex-wrap">
              <div style="width: 195px; max-width: 100%;">
                <v-text-field
                  v-model="previewSearchQuery"
                  placeholder="بحث برقم أو نص..."
                  prepend-inner-icon="mdi-magnify"
                  variant="outlined"
                  density="compact"
                  hide-details
                  clearable
                />
              </div>

              <v-btn
                size="small"
                :prepend-icon="showAnswers ? 'mdi-eye-off-outline' : 'mdi-eye-check-outline'"
                :variant="showAnswers ? 'flat' : 'tonal'"
                :color="showAnswers ? 'success' : 'primary'"
                rounded="lg"
                class="font-weight-bold"
                @click="showAnswers = !showAnswers"
              >
                {{ showAnswers ? 'إخفاء الإجابات' : 'مفتاح الإجابة' }}
              </v-btn>
            </div>
          </div>
        </div>

        <!-- Loading state for lazy-loaded version questions -->
        <div v-if="loadingPreviewQuestions" class="text-center pa-10 flex-grow-1 d-flex flex-column align-center justify-center">
          <v-progress-circular indeterminate color="primary" size="36" class="mb-3" />
          <div class="text-body-2 font-weight-bold">جاري تحميل أسئلة النموذج...</div>
        </div>

        <!-- Questions List (Clean Sectioned Compact Cards) -->
        <div
          ref="previewScrollHost"
          class="preview-questions-scroll d-flex flex-column gap-2"
          v-else-if="filteredPreviewQuestions.length"
        >
          <template v-for="(entry, listIdx) in filteredPreviewQuestions" :key="entry.question.orderId || entry.origIdx">
            <!-- Standalone Ministerial Section Header (Outside Question Card) -->
            <div v-if="entry.question.sectionHeader" class="preview-section-banner">
              <v-icon size="16" color="slate-700" class="flex-shrink-0">mdi-bookmark-outline</v-icon>
              <span>{{ entry.question.sectionHeader }}</span>
            </div>

            <!-- Compact Clean Question Card -->
            <div class="preview-q-card rounded-xl border-subtle pa-3 px-4">
              <!-- Row 1: Inline Number + Question Text + Compact Mark & Controls -->
              <div class="d-flex align-start justify-space-between gap-3">
                <div class="d-flex align-start gap-2 flex-grow-1 min-w-0">
                  <span class="preview-q-num flex-shrink-0">
                    {{ entry.question.orderIndex || entry.origIdx + 1 }}
                  </span>
                  <div class="flex-grow-1 min-w-0">
                    <!-- Question Text -->
                    <div
                      v-if="entry.question.content"
                      class="preview-q-text quran-friendly-text"
                      v-html="parseScientificMarkup(entry.question.content)"
                    />
                    <!-- Subtle non-generic metadata tags (hidden when 'عام') -->
                    <div
                      v-if="hasMeaningfulQuestionMeta(entry.question)"
                      class="d-flex align-center gap-2 flex-wrap mt-1"
                    >
                      <span v-if="!isImportedModels && entry.question.difficulty" class="preview-meta-tag">
                        {{ getDifficultyText(entry.question.difficulty) }}
                      </span>
                      <span v-if="!isImportedModels && entry.question.bloomLevel" class="preview-meta-tag">
                        {{ entry.question.bloomLevel }}
                      </span>
                      <span v-if="cleanUnitLessonLabel(entry.question)" class="preview-meta-tag">
                        {{ cleanUnitLessonLabel(entry.question) }}
                      </span>
                    </div>
                  </div>
                </div>

                <!-- Far Left: Compact Type + Mark + Draft Controls -->
                <div class="d-flex align-center gap-1 flex-shrink-0">
                  <span class="preview-type-pill">
                    {{ getTypeText(entry.question.questionType) }}
                  </span>
                  <span class="preview-mark-pill">
                    {{ entry.question.assignedMark }} درجة
                  </span>

                  <template v-if="!isImportedModels && !exam.is_approved">
                    <custom-btn
                      type="show"
                      :isIcon="true"
                      label="تحريك لأعلى"
                      icon="mdi-arrow-up"
                      variant="text"
                      :disabled="entry.origIdx === 0"
                      title="تحريك لأعلى"
                      :click="() => { moveQuestion(previewVersionIdx, entry.origIdx, -1) }"
                    />
                    <custom-btn
                      type="show"
                      :isIcon="true"
                      label="تحريك لأسفل"
                      icon="mdi-arrow-down"
                      variant="text"
                      :disabled="entry.origIdx === previewVersion.questions.length - 1"
                      title="تحريك لأسفل"
                      :click="() => { moveQuestion(previewVersionIdx, entry.origIdx, 1) }"
                    />
                    <custom-btn
                      type="show"
                      :isIcon="true"
                      label="حذف من النموذج"
                      icon="mdi-delete-outline"
                      color="error"
                      variant="text"
                      title="حذف من النموذج"
                      :click="() => { openDeleteQuestionDialog(previewVersionIdx, entry.origIdx) }"
                    />
                  </template>
                </div>
              </div>

              <!-- Question Embedded / Ministry Image -->
              <div v-if="entry.question.image" class="mt-2 ps-8">
                <img
                  :src="getMediaUrl(entry.question.image)"
                  alt="صورة السؤال"
                  class="rounded-lg border-subtle preview-question-img bg-white pa-2"
                />
              </div>

              <!-- Options: Compact Inline Pills for True/False OR Crisp 2x2 Grid for MCQ -->
              <div v-if="entry.question.options && entry.question.options.length" class="mt-2 ps-8">
                <!-- Compact Inline Row for 2-option True/False -->
                <div v-if="isPreviewTfQuestion(entry.question)" class="d-flex align-center gap-2 flex-wrap">
                  <div
                    v-for="(opt, optIdx) in entry.question.options"
                    :key="opt.id || optIdx"
                    class="preview-tf-pill"
                    :class="{ 'is-correct-option': showAnswers && opt.isTrue }"
                  >
                    <span class="preview-opt-badge" :class="{ 'is-correct-badge': showAnswers && opt.isTrue }">
                      {{ getOptionLetter(optIdx) }}
                    </span>
                    <span class="font-weight-bold text-body-2" :class="{ 'text-success': showAnswers && opt.isTrue }">
                      {{ opt.text }}
                    </span>
                    <v-icon v-if="showAnswers && opt.isTrue" size="16" color="success">mdi-check-circle</v-icon>
                  </div>
                </div>

                <!-- Compact 2x2 Grid for MCQ -->
                <div v-else class="preview-mcq-grid">
                  <div
                    v-for="(opt, optIdx) in entry.question.options"
                    :key="opt.id || optIdx"
                    class="preview-mcq-item"
                    :class="{ 'is-correct-option': showAnswers && opt.isTrue }"
                  >
                    <span class="preview-opt-badge" :class="{ 'is-correct-badge': showAnswers && opt.isTrue }">
                      {{ getOptionLetter(optIdx) }}
                    </span>
                    <div class="flex-grow-1 min-w-0">
                      <span
                        v-if="opt.text"
                        class="text-body-2 quran-friendly-text"
                        :class="{ 'font-weight-bold text-success': showAnswers && opt.isTrue }"
                        v-html="parseScientificMarkup(opt.text)"
                      />
                      <div v-if="opt.image" class="mt-1">
                        <img
                          :src="getMediaUrl(opt.image)"
                          alt="صورة الخيار"
                          class="rounded border-subtle preview-option-img"
                        />
                      </div>
                    </div>
                    <v-icon v-if="showAnswers && opt.isTrue" size="16" color="success" class="flex-shrink-0">
                      mdi-check-circle
                    </v-icon>
                  </div>
                </div>
              </div>

              <!-- Fallback True/False without options array -->
              <div v-else-if="entry.question.questionType === 'True/False' || entry.question.questionType === 'صح وخطأ'" class="mt-2 ps-8">
                <div class="d-flex align-center gap-2">
                  <div class="preview-tf-pill" :class="{ 'is-correct-option': showAnswers && entry.question.isTrue }">
                    <v-icon size="15" :color="showAnswers && entry.question.isTrue ? 'success' : undefined">mdi-check</v-icon>
                    <span class="font-weight-bold text-body-2" :class="{ 'text-success': showAnswers && entry.question.isTrue }">صح</span>
                  </div>
                  <div class="preview-tf-pill" :class="{ 'is-correct-option': showAnswers && !entry.question.isTrue }">
                    <v-icon size="15" :color="showAnswers && !entry.question.isTrue ? 'success' : undefined">mdi-close</v-icon>
                    <span class="font-weight-bold text-body-2" :class="{ 'text-success': showAnswers && !entry.question.isTrue }">خطأ</span>
                  </div>
                </div>
              </div>

              <!-- Essay / Model Answer Display -->
              <div v-else-if="showAnswers && entry.question.answerText" class="mt-2 ms-8 pa-2 px-3 rounded-lg border-subtle bg-surface-variant">
                <span class="text-caption font-weight-bold text-success d-block mb-1">
                  <v-icon start size="14">mdi-text-box-check-outline</v-icon>
                  الإجابة النموذجية المعتمدة:
                </span>
                <div class="text-caption text-medium-emphasis" v-html="$sanitizeHtml(entry.question.answerText)" />
              </div>
            </div>
          </template>
        </div>

        <div v-else class="text-center text-medium-emphasis pa-10">
          <v-icon size="44" class="mb-2">mdi-file-search-outline</v-icon>
          <div class="font-weight-bold">لا توجد أسئلة مطابقة لخيارات البحث أو التصفية</div>
        </div>
      </div>

      <template #actions>
        <div class="d-flex align-center justify-space-between w-100 flex-wrap gap-2">
          <div class="d-flex align-center gap-1">
            <v-btn
              icon="mdi-chevron-right"
              size="x-small"
              variant="tonal"
              color="secondary"
              :disabled="previewVersionIdx <= 0"
              title="النموذج السابق"
              @click="selectPreviewVersion(previewVersionIdx - 1)"
            />
            <v-chip size="small" variant="tonal" color="primary" class="font-mono font-weight-bold">
              {{ previewVersionIdx + 1 }} / {{ exam?.versions?.length || 0 }}
            </v-chip>
            <v-btn
              icon="mdi-chevron-left"
              size="x-small"
              variant="tonal"
              color="secondary"
              :disabled="!exam || previewVersionIdx >= exam.versions.length - 1"
              title="النموذج التالي"
              @click="selectPreviewVersion(previewVersionIdx + 1)"
            />
          </div>

          <custom-btn
            label="إغلاق"
            variant="outlined"
            color="secondary"
            class="font-weight-bold px-5"
            :click="() => previewDialog = false"
          />
        </div>
      </template>
    </CustomDialog>

    <!-- Print Model (Question Paper) Dialog — Maximized Paper Viewing Stage -->
    <CustomDialog
      v-model="printQuestionsDialog"
      width="98vw"
      height="96vh"
      :title="printQuestionsDialogTitle"
      :showClose="true"
    >
      <ExamPrintQuestionsView
        v-if="printQuestionsDialog && exam && activePrintVersion"
        :key="`pq-${exam.id}-${activePrintVersion.id}`"
        :dialog-mode="true"
        :hide-print="true"
        :exam-id="exam.id"
        :version-id="activePrintVersion.id"
        :exam-data="exam"
        :version-data="activePrintVersion"
      />
    </CustomDialog>

    <!-- Print Answer Key Dialog -->
    <CustomDialog
      v-model="printKeyDialog"
      width="1020"
      height="90vh"
      :title="activePrintVersion ? `معاينة مفتاح الإجابة — ${activePrintVersion.display_label || 'نموذج ' + activePrintVersion.versionCode}` : 'معاينة مفتاح الإجابة'"
      :subTitle="exam ? `${exam.title}${exam.subjectName && exam.subjectName !== exam.title ? ' • ' + exam.subjectName : ''}` : ''"
      :showClose="true"
    >
      <ExamPrintKeyView
        v-if="printKeyDialog && exam && activePrintVersion"
        :key="`pk-${exam.id}-${activePrintVersion.id}`"
        :dialog-mode="true"
        :hide-print="true"
        :exam-id="exam.id"
        :version-id="activePrintVersion.id"
        :exam-data="exam"
        :version-data="activePrintVersion"
      />
      <template #actions>
        <custom-btn
          label="إغلاق"
          variant="outlined"
          color="secondary"
          class="font-weight-bold px-5"
          :click="() => printKeyDialog = false"
        />
      </template>
    </CustomDialog>

    <!-- Print OMR Bubble Sheet Dialog -->
    <CustomDialog
      v-model="printSheetsDialog"
      width="1140"
      height="93vh"
      :title="printSheetsDialogTitle"
      :showClose="true"
    >
      <ExamPrintSheetsView
        v-if="printSheetsDialog && exam && activePrintVersion"
        :key="`ps-${exam.id}-${activePrintVersion.id}`"
        :dialog-mode="true"
        :hide-print="true"
        :exam-id="exam.id"
        :version-id="activePrintVersion.id"
        :exam-data="exam"
        :version-data="activePrintVersion"
      />
    </CustomDialog>

    <!-- Async Celery Approve, Seat & Freeze Progress Dialog -->
    <ExamApproveSeatingDialog
      v-model="approveConfirmDialog"
      :exam="exam"
      @approved="onExamApprovedByJob"
      @job-updated="onApprovalJobUpdated"
    />

    <!-- Rollback Batch Confirmation Dialog -->
    <v-dialog v-model="rollbackBatchDialog" max-width="480">
      <v-card rounded="xl" class="pa-5">
        <div class="d-flex align-center gap-3 mb-3">
          <v-avatar size="40" color="error" variant="tonal" rounded="lg">
            <v-icon size="22" color="error">mdi-undo-variant</v-icon>
          </v-avatar>
          <div>
            <div class="text-subtitle-1 font-weight-black">التراجع عن دفعة الاستيراد</div>
            <div class="text-caption text-medium-emphasis">حذف جميع النماذج المرفوعة في هذه الدفعة فقط</div>
          </div>
        </div>
        <p class="text-body-2 text-medium-emphasis mb-4" v-if="targetBatch">
          سيتم حذف جميع النماذج ({{ targetBatch.models_count }} نموذجاً) المرتبطة بـ<strong>الدفعة {{ targetBatch.batch_seq || 1 }}</strong>
          <span class="font-mono text-caption">(#{{ targetBatch.id }})</span>
          وأسئلتها المعزولة، مع الإبقاء على بقية النماذج سليمة تماماً.
        </p>
        <div class="d-flex align-center justify-end gap-2 pt-2 border-t">
          <custom-btn type="cancel" label="إلغاء" variant="text" class="font-weight-bold" :click="() => rollbackBatchDialog = false" />
          <custom-btn type="del" label="تأكيد التراجع" color="error" :loading="rollbackLoading" class="font-weight-bold" :click="performRollbackBatch" />
        </div>
      </v-card>
    </v-dialog>

    <!-- Delete Version Dialog -->
    <v-dialog v-model="deleteVersionDialog" max-width="450">
      <v-card rounded="xl" class="pa-5">
        <div class="d-flex align-center gap-3 mb-3">
          <v-avatar size="40" color="error" variant="tonal" rounded="lg">
            <v-icon size="22" color="error">mdi-delete-outline</v-icon>
          </v-avatar>
          <div>
            <div class="text-subtitle-1 font-weight-black">تأكيد حذف النموذج</div>
            <div class="text-caption text-medium-emphasis">هل أنت متأكد من حذف هذا النموذج نهائياً؟</div>
          </div>
        </div>
        <p class="text-body-2 text-medium-emphasis mb-4">
          سيتم حذف النموذج وجميع ترتيبات أسئلته من قاعدة البيانات. لا يمكن التراجع عن هذا الإجراء.
        </p>
        <div class="d-flex align-center justify-end gap-2 pt-2 border-t">
          <custom-btn type="cancel" label="إلغاء" variant="text" class="font-weight-bold" :click="() => deleteVersionDialog = false" />
          <custom-btn type="del" label="تأكيد الحذف" color="error" :loading="deleteLoading" class="font-weight-bold" :click="performDeleteVersion" />
        </div>
      </v-card>
    </v-dialog>

    <!-- Delete Question Dialog -->
    <v-dialog v-model="deleteQuestionDialog" max-width="450">
      <v-card rounded="xl" class="pa-5">
        <div class="d-flex align-center gap-3 mb-3">
          <v-avatar size="40" color="error" variant="tonal" rounded="lg">
            <v-icon size="22" color="error">mdi-delete-outline</v-icon>
          </v-avatar>
          <div>
            <div class="text-subtitle-1 font-weight-black">تأكيد حذف السؤال</div>
            <div class="text-caption text-medium-emphasis">هل تريد إزالة هذا السؤال من النموذج؟</div>
          </div>
        </div>
        <p class="text-body-2 text-medium-emphasis mb-4">
          سيتم إزالة هذا السؤال من ترتيب النموذج في قاعدة البيانات دون حذفه من بنك الأسئلة الرئيسي.
        </p>
        <div class="d-flex align-center justify-end gap-2 pt-2 border-t">
          <custom-btn type="cancel" label="إلغاء" variant="text" class="font-weight-bold" :click="() => deleteQuestionDialog = false" />
          <custom-btn type="del" label="تأكيد الحذف" color="error" :loading="deleteLoading" class="font-weight-bold" :click="performDeleteQuestion" />
        </div>
      </v-card>
    </v-dialog>

  </div>
</template>

<script>
import { examsService } from '@/services/examsService'
import { examApprovalJobService } from '@/services/examApprovalJobService'
import { cleanRelativePath, triggerWebkitDirectoryInput } from '@/utils/directoryPicker'
import { parseScientificMarkup, ensureKaTeXLoaded } from '@/utils/scientificRenderer'
import settings from '../../../settings'
import ExamPrintQuestionsView from './ExamPrintQuestionsView.vue'
import ExamPrintKeyView from './ExamPrintKeyView.vue'
import ExamPrintSheetsView from './ExamPrintSheetsView.vue'
import ExamApproveSeatingDialog from './components/ExamApproveSeatingDialog.vue'

export default {
  name: 'ExamModelsView',
  components: {
    ExamPrintQuestionsView,
    ExamPrintKeyView,
    ExamPrintSheetsView,
    ExamApproveSeatingDialog,
  },

  data() {
    return {
      loading: false,
      error: null,
      exam: null,
      filterInstitutionType: null,
      institutionTypeOptions: [
        { text: "تعليم مدرسي", value: "school", icon: "mdi-school" },
        { text: "تعليم جامعي", value: "university", icon: "mdi-domain" },
        { text: "معاهد وتدريب مهني", value: "institute", icon: "mdi-tools" },
      ],
      filterCollege: null,
      filterDepartment: null,
      filterSpecialization: null,
      filterSemesterSubject: null,
      filterInstituteField: null,
      filterInstituteEducationSystem: null,
      filterInstituteSpecialization: null,
      filterInstituteCurriculum: null,
      filterInstituteSubject: null,
      filterStage: null,
      filterClassTrack: null,
      filterSubject: null,
      selectedExamId: null,
      showAnswers: false,
      shufflingVersionId: null,

      // Unified Models Table state (supports 2..100+ models)
      versionSearch: '',
      versionsPage: 1,
      versionsPerPage: 10,

      // Preview Modal state
      previewDialog: false,
      previewVersionIdx: 0,
      loadingPreviewQuestions: false,
      canScrollModelsRight: false,
      canScrollModelsLeft: false,

      // Per-Model Print Dialogs state (Model Paper, Answer Key, OMR Sheet)
      printQuestionsDialog: false,
      printKeyDialog: false,
      printSheetsDialog: false,
      activePrintVersion: null,
      previewTypeFilter: 'all',
      previewSearchQuery: '',

      // Replace single model file state
      replacingVersionId: null,
      targetReplaceVersion: null,

      // Approve & Freeze state
      approveConfirmDialog: false,
      activeApprovalJob: null,

      // Rollback Batch state
      rollbackBatchDialog: false,
      rollbackLoading: false,
      targetBatch: null,

      // Delete dialogs
      deleteVersionDialog: false,
      deleteQuestionDialog: false,
      deleteLoading: false,
      targetVersion: null,
      targetVersionIdx: null,
      targetQuestionIdx: null,
    }
  },

  computed: {
    isImportedModels() {
      return this.exam?.creation_mode === 'imported_models'
    },

    modelsTableHeaders() {
      return [
        { title: 'الرمز', key: 'versionCode', sortable: false },
        { title: 'النموذج', key: 'display_label', sortable: false },
        { title: this.isImportedModels ? 'الملف المصدر' : 'ملف الصعوبة', key: 'source_info', sortable: false },
        { title: 'الأسئلة', key: 'questions_count', align: 'center', sortable: false },
        { title: 'الدرجة', key: 'total_marks', align: 'center', sortable: false },
        { title: 'الحالة', key: 'key_status', align: 'center', sortable: false },
      ]
    },

    importBatchesHeaders() {
      return [
        { title: 'رقم الدفعة', key: 'id', sortable: false },
        { title: 'تاريخ الرفع', key: 'created_at', sortable: false },
        { title: 'بواسطة', key: 'uploaded_by_name', sortable: false },
        { title: 'طريقة الرفع', key: 'import_mode', sortable: false },
        { title: 'النماذج', key: 'models_count', align: 'center', sortable: false },
        { title: 'الأسئلة', key: 'total_questions_count', align: 'center', sortable: false },
        { title: 'الحالة', key: 'status', align: 'center', sortable: false },
      ]
    },

    isApprovalLocked() {
      return Boolean(this.exam?.is_approved || this.activeApprovalJob?.is_active)
    },

    importBatchesTableItems() {
      const raw = this.exam?.import_batches || []
      const total = raw.length
      const list = raw.map((b, idx) => ({
        ...b,
        batch_seq: total - idx,
      }))
      return {
        results: list,
        pagination: {
          count: list.length,
          num_pages: 1,
          current_page: 1,
          page_size: Math.max(10, list.length),
        },
      }
    },

    filteredVersions() {
      const naturalSort = (a, b) => {
        const ca = String(a?.versionCode || '')
        const cb = String(b?.versionCode || '')
        const cmp = ca.localeCompare(cb, undefined, { numeric: true, sensitivity: 'base' })
        if (cmp !== 0) return cmp
        return Number(a?.sequence_order || 0) - Number(b?.sequence_order || 0)
      }
      const versions = [...(this.exam?.versions || [])]
        .sort(naturalSort)
        .map((v, idx) => ({ ...v, _index: idx }))
      const q = (this.versionSearch || '').trim().toLowerCase()
      if (!q) return versions
      return versions.filter(v => {
        const hay = [
          v.versionCode,
          v.display_label,
          v.source_file_name,
          v.source_sheet_name,
          String(v.sequence_order || ''),
        ].filter(Boolean).join(' ').toLowerCase()
        return hay.includes(q)
      })
    },

    versionsTableItems() {
      const all = this.filteredVersions
      const perPage = Math.max(1, Number(this.versionsPerPage) || 10)
      const numPages = Math.max(1, Math.ceil(all.length / perPage))
      const currentPage = Math.min(Math.max(1, Number(this.versionsPage) || 1), numPages)
      const start = (currentPage - 1) * perPage
      return {
        results: all.slice(start, start + perPage),
        pagination: {
          count: all.length,
          num_pages: numPages,
          current_page: currentPage,
          page_size: perPage,
        },
      }
    },

    previewVersion() {
      if (!this.exam?.versions?.length) return null
      return this.exam.versions[this.previewVersionIdx] || this.exam.versions[0]
    },

    printQuestionsDialogTitle() {
      const verLabel = this.activePrintVersion
        ? (this.activePrintVersion.display_label || `نموذج ${this.activePrintVersion.versionCode}`)
        : ''
      const examPart = this.exam?.subjectName || this.exam?.title || ''
      return [
        'معاينة النموذج',
        verLabel,
        examPart,
      ].filter(Boolean).join(' — ')
    },

    printSheetsDialogTitle() {
      const verLabel = this.activePrintVersion
        ? (this.activePrintVersion.display_label || `نموذج ${this.activePrintVersion.versionCode}`)
        : ''
      const examPart = this.exam?.subjectName || this.exam?.title || ''
      return [
        'معاينة ورقة التظليل (OMR)',
        verLabel,
        examPart,
      ].filter(Boolean).join(' — ')
    },

    previewVersionSubtitle() {
      if (!this.previewVersion) return ''
      const parts = []
      if (this.previewVersion.source_file_name) parts.push(`الملف: ${this.previewVersion.source_file_name}`)
      if (this.previewVersion.source_sheet_name) parts.push(`الشيت: ${this.previewVersion.source_sheet_name}`)
      if (this.previewVersion.content_hash) parts.push(`SHA-256: ${this.previewVersion.content_hash.slice(0, 16)}…`)
      return parts.join('  •  ') || `الاختبار: ${this.exam?.title || ''}`
    },

    previewStats() {
      const qs = this.previewVersion?.questions || []
      let tf = 0
      let mcq = 0
      qs.forEach(q => {
        if (this.isPreviewTfQuestion(q)) tf += 1
        else mcq += 1
      })
      return { total: qs.length, tf, mcq }
    },

    filteredPreviewQuestions() {
      const qs = this.previewVersion?.questions || []
      const search = (this.previewSearchQuery || '').trim().toLowerCase()
      return qs
        .map((question, origIdx) => ({ question, origIdx }))
        .filter(({ question, origIdx }) => {
          if (this.previewTypeFilter === 'tf' && !this.isPreviewTfQuestion(question)) return false
          if (this.previewTypeFilter === 'mcq' && this.isPreviewTfQuestion(question)) return false
          if (!search) return true
          const numStr = String(question.orderIndex || origIdx + 1)
          const contentStr = String(question.content || '').toLowerCase()
          const optsStr = (question.options || []).map(o => o.text || '').join(' ').toLowerCase()
          return numStr === search || contentStr.includes(search) || optsStr.includes(search)
        })
    },

    filterInstituteSpecParam() {
      const p = {}
      if (this.filterInstituteField) p.field = this.filterInstituteField
      if (this.filterInstituteEducationSystem) p.education_system = this.filterInstituteEducationSystem
      return Object.keys(p).length ? p : null
    },

    hasSelectedExam() {
      return !!this.selectedExamId && !!this.exam && !!this.exam.id
    },

    hasAnyFilterActive() {
      return (
        !!this.filterInstitutionType ||
        !!this.filterCollege ||
        !!this.filterDepartment ||
        !!this.filterSpecialization ||
        !!this.filterSemesterSubject ||
        !!this.filterInstituteField ||
        !!this.filterInstituteEducationSystem ||
        !!this.filterInstituteSpecialization ||
        !!this.filterInstituteCurriculum ||
        !!this.filterInstituteSubject ||
        !!this.filterStage ||
        !!this.filterClassTrack ||
        !!this.filterSubject ||
        !!this.selectedExamId
      )
    },

    questionsCountRangeText() {
      const versions = this.exam?.versions || []
      if (!versions.length) return '0'
      const counts = versions.map(v => v.questions_count ?? (v.questions ? v.questions.length : 0))
      const min = Math.min(...counts)
      const max = Math.max(...counts)
      return min === max ? String(min) : `${min} - ${max}`
    },

    examTotalMarksDisplay() {
      if (this.exam?.total_marks) return this.exam.total_marks
      const v0 = this.exam?.versions?.[0]
      return v0 ? (v0.total_marks ?? this.calculateTotalScore(v0)) : 0
    },

    frozenVersionsCount() {
      return (this.exam?.versions || []).filter(v => v.key_status === 'FROZEN').length
    },

    canSelectExam() {
      if (this.filterInstitutionType === 'school') return Boolean(this.filterSubject)
      if (this.filterInstitutionType === 'university') return Boolean(this.filterSemesterSubject)
      if (this.filterInstitutionType === 'institute') return Boolean(this.filterInstituteSubject)
      return false
    },

    examFilterParam() {
      const p = {}
      if (this.filterInstitutionType && this.filterInstitutionType !== 'all') {
        p.institution_type = this.filterInstitutionType
      }
      if (this.filterInstitutionType === 'school') {
        if (this.filterClassTrack) p.class_track = this.filterClassTrack
        if (this.filterStage) p.stage = this.filterStage
        if (this.filterSubject) p.subject = this.filterSubject
      } else if (this.filterInstitutionType === 'university') {
        if (this.filterSemesterSubject) p.semester_subject = this.filterSemesterSubject
        if (this.filterSpecialization) p.specialization = this.filterSpecialization
        if (this.filterDepartment) p.department = this.filterDepartment
        if (this.filterCollege) p.college = this.filterCollege
      } else if (this.filterInstitutionType === 'institute') {
        if (this.filterInstituteSubject) p.subject = this.filterInstituteSubject
        else if (this.filterInstituteField) p.field = this.filterInstituteField
      } else {
        if (this.filterSubject) p.subject = this.filterSubject
      }
      return Object.keys(p).length > 0 ? p : null
    },
  },

  watch: {
    previewVersionIdx() {
      if (this.previewDialog && this.previewVersion) {
        this.ensureVersionQuestionsLoaded(this.previewVersion)
        this.$nextTick(() => this.scrollActiveModelTileIntoView())
      }
    },
    previewDialog(val) {
      if (val) {
        this.$nextTick(() => {
          setTimeout(() => {
            this.updateModelsScrollState()
            this.scrollActiveModelTileIntoView()
          }, 90)
          setTimeout(() => this.updateModelsScrollState(), 360)
        })
      }
    },
  },

  async created() {
    await this.loadData()
  },

  beforeUnmount() {
    if (this._approvalBgTimer) clearInterval(this._approvalBgTimer)
  },

  mounted() {
    ensureKaTeXLoaded()
  },

  methods: {
    parseScientificMarkup(content) {
      return parseScientificMarkup(content)
    },

    getMediaUrl(path) {
      if (!path || typeof path !== 'string') return ''
      if (path.startsWith('data:') || path.startsWith('blob:')) return path
      let cleanUrl = path
      if (!path.startsWith('http://') && !path.startsWith('https://')) {
        const normalizedPath = path.startsWith('/media/')
          ? path
          : (path.startsWith('media/') ? `/${path}` : `/media/${path.replace(/^\/+/, '')}`)
        const base = (settings?.url || '').replace(/\/+$/, '')
        cleanUrl = base ? `${base}${normalizedPath}` : normalizedPath
      }
      const token =
        localStorage.getItem('token') ||
        localStorage.getItem('access_token') ||
        sessionStorage.getItem('token') ||
        sessionStorage.getItem('access_token') ||
        ''
      if (token && cleanUrl.includes('/media/') && !cleanUrl.includes('token=')) {
        cleanUrl = `${cleanUrl}${cleanUrl.includes('?') ? '&' : '?'}token=${encodeURIComponent(token)}`
      }
      return cleanUrl
    },

    formatDateTime(iso) {
      if (!iso) return '—'
      try {
        return new Date(iso).toLocaleString('ar-YE', {
          year: 'numeric',
          month: 'short',
          day: 'numeric',
          hour: '2-digit',
          minute: '2-digit',
        })
      } catch {
        return iso
      }
    },

    async getVersionsTableData(tableParams = null) {
      if (tableParams?.params) {
        const p = tableParams.params
        if (p.search !== undefined) {
          const nextSearch = String(p.search || '')
          if (nextSearch !== this.versionSearch) {
            this.versionSearch = nextSearch
            this.versionsPage = 1
          }
        }
        const incomingPageSize = p.page_size || p.perPage
        if (incomingPageSize) {
          const nextSize = Number(incomingPageSize)
          if (nextSize > 0 && nextSize !== this.versionsPerPage) {
            this.versionsPerPage = nextSize
            this.versionsPage = 1
          }
        }
        if (p.page) this.versionsPage = Number(p.page)
      }
      return this.versionsTableItems
    },

    getVersionActionList(item) {
      const actions = [
        { title_ar: 'معاينة أسئلة وبيانات النموذج', title_en: 'Preview Model', click: () => this.openPreviewModal(item) },
        { title_ar: 'معاينة النموذج', title_en: 'Preview Model Paper', click: () => this.openPrintQuestionsDialog(item) },
        { title_ar: 'معاينة مفتاح الإجابة', title_en: 'Preview Answer Key', click: () => this.openPrintKeyDialog(item) },
        { title_ar: 'معاينة أوراق OMR', title_en: 'Preview OMR Sheet', click: () => this.openPrintSheetsDialog(item) },
      ]
      if (!this.isApprovalLocked) {
        if (this.isImportedModels) {
          actions.push({
            title_ar: 'استبدال النموذج (ملف Excel / ZIP)',
            title_en: 'Replace Model Excel or ZIP',
            click: () => this.triggerReplaceModel(item),
          })
          actions.push({
            title_ar: 'استبدال النموذج (مجلد كامل مع الصور)',
            title_en: 'Replace Model Folder',
            click: () => this.triggerReplaceModelFolder(item),
          })
        } else {
          actions.push({
            title_ar: 'خلط أسئلة النموذج',
            title_en: 'Shuffle Model Questions',
            click: () => this.shuffleAndSave(item),
          })
        }
        actions.push({
          title_ar: 'حذف النموذج',
          title_en: 'Delete Model',
          click: () => this.openDeleteVersionDialog(item),
        })
      }
      return actions
    },

    resolveCanonicalVersion(item) {
      if (!item) return null
      return (this.exam?.versions || []).find(v => Number(v.id) === Number(item.id)) || item
    },

    openPrintQuestionsDialog(item) {
      const version = this.resolveCanonicalVersion(item)
      if (!this.exam?.id || !version) return
      this.activePrintVersion = version
      this.printQuestionsDialog = true
    },

    openPrintKeyDialog(item) {
      const version = this.resolveCanonicalVersion(item)
      if (!this.exam?.id || !version) return
      this.activePrintVersion = version
      this.printKeyDialog = true
    },

    openPrintSheetsDialog(item) {
      const version = this.resolveCanonicalVersion(item)
      if (!this.exam?.id || !version) return
      this.activePrintVersion = version
      this.printSheetsDialog = true
    },

    async ensureVersionQuestionsLoaded(version, force = false) {
      if (!version || !this.exam?.id) return
      if (!force && version.questions_loaded) return
      this.loadingPreviewQuestions = true
      try {
        const res = await examsService.getExamVersionQuestions(this.exam.id, version.id)
        if (res?.success) {
          version.questions = res.questions || []
          version.questions_count = res.questions_count ?? version.questions.length
          version.total_marks = res.total_marks ?? version.total_marks
          version.questions_loaded = true
        }
      } catch (err) {
        console.error('فشل تحميل أسئلة النموذج:', err)
      } finally {
        this.loadingPreviewQuestions = false
      }
    },

    async openPreviewModal(item) {
      const idx = (this.exam?.versions || []).findIndex(v => v.id === item.id)
      this.previewVersionIdx = idx >= 0 ? idx : 0
      this.previewDialog = true
      const target = this.exam?.versions?.[this.previewVersionIdx]
      if (target) {
        await this.ensureVersionQuestionsLoaded(target)
      }
    },

    selectPreviewVersion(idx) {
      if (!this.exam?.versions?.length) return
      const clamped = Math.max(0, Math.min(this.exam.versions.length - 1, idx))
      this.previewVersionIdx = clamped
      this.$nextTick(() => {
        if (this.$refs.previewScrollHost) {
          this.$refs.previewScrollHost.scrollTop = 0
        }
      })
    },

    getModelBoxLabel(version, idx) {
      const label = String(version?.display_label || '').trim()
      const code = String(version?.versionCode || '').trim()
      if (label && label !== code) return label
      return `نموذج ${idx + 1}`
    },

    updateModelsScrollState() {
      const el = this.$refs.modelsStripRef
      if (!el || !el.firstElementChild || !el.lastElementChild) {
        this.canScrollModelsRight = false
        this.canScrollModelsLeft = false
        return
      }
      const hostRect = el.getBoundingClientRect()
      if (!hostRect.width) return
      const firstRect = el.firstElementChild.getBoundingClientRect()
      const lastRect = el.lastElementChild.getBoundingClientRect()
      const minLeft = Math.min(firstRect.left, lastRect.left)
      const maxRight = Math.max(firstRect.right, lastRect.right)
      this.canScrollModelsRight = maxRight > hostRect.right + 2
      this.canScrollModelsLeft = minLeft < hostRect.left - 2
    },

    scrollModelsStrip(direction) {
      const el = this.$refs.modelsStripRef
      if (!el) return
      const step = Math.max(200, Math.round(el.clientWidth * 0.7))
      el.scrollBy({
        left: direction === 'left' ? -step : step,
        behavior: 'smooth',
      })
      setTimeout(() => this.updateModelsScrollState(), 320)
    },

    onModelsStripWheel(event) {
      const el = this.$refs.modelsStripRef
      if (!el) return
      const rawDelta = Math.abs(event.deltaX) > Math.abs(event.deltaY) ? event.deltaX : event.deltaY
      if (!rawDelta) return
      const isRtl = getComputedStyle(el).direction === 'rtl'
      el.scrollBy({ left: isRtl ? -rawDelta : rawDelta })
      this.updateModelsScrollState()
    },

    scrollActiveModelTileIntoView() {
      const el = this.$refs.modelsStripRef
      if (!el) return
      const activeTile = el.children?.[this.previewVersionIdx]
      if (activeTile && typeof activeTile.scrollIntoView === 'function') {
        activeTile.scrollIntoView({ behavior: 'smooth', inline: 'center', block: 'nearest' })
      }
      setTimeout(() => this.updateModelsScrollState(), 250)
    },

    goToAppendModels() {
      if (!this.exam?.id) return
      this.$router.push({
        path: '/question-bank-import',
        query: {
          mode: 'ready-models',
          examId: this.exam.id,
          examTitle: this.exam.title,
        },
      })
    },

    // ── REPLACE SINGLE MODEL (EXCEL / ZIP / FOLDER) ──
    triggerReplaceModel(version) {
      this.targetReplaceVersion = version
      if (this.$refs.replaceFileInput) {
        this.$refs.replaceFileInput.value = ''
        this.$refs.replaceFileInput.click()
      }
    },

    triggerReplaceModelFolder(version) {
      this.targetReplaceVersion = version
      triggerWebkitDirectoryInput(this.$refs.replaceFolderInput)
    },

    async submitReplaceFormData(fd, version) {
      this.replacingVersionId = version.id
      try {
        const res = await examsService.replaceReadyModelVersion(this.exam.id, version.id, fd)
        await this.refreshExamDetails()
        if (this.$alert) {
          this.$alert('success', { message: res?.message || `تم استبدال ملف نموذج ${version.versionCode} بنجاح` })
        }
      } catch (err) {
        const msg = err?.response?.data?.message || err?.response?.data?.error || err?.response?.data?.detail || 'فشل استبدال ملف النموذج. تأكد من سلامة بيانات الملف.'
        if (this.$alert) {
          this.$alert('errorData', { message: msg })
        }
      } finally {
        this.replacingVersionId = null
        this.targetReplaceVersion = null
      }
    },

    async onReplaceFileSelected(event) {
      const file = event.target?.files?.[0]
      if (!file || !this.targetReplaceVersion || !this.exam?.id) return
      const fd = new FormData()
      fd.append('file', file)
      await this.submitReplaceFormData(fd, this.targetReplaceVersion)
    },

    async onReplaceFolderSelected(event) {
      const fileList = Array.from(event.target?.files || []).filter((f) => {
        const name = f.name || ''
        return !name.startsWith('~$') && !name.startsWith('.')
      })
      if (event.target) event.target.value = ''
      if (!fileList.length || !this.targetReplaceVersion || !this.exam?.id) return
      const fd = new FormData()
      fileList.forEach(file => {
        fd.append('files', file)
        fd.append('relative_paths', cleanRelativePath(file.webkitRelativePath || file.name))
      })
      await this.submitReplaceFormData(fd, this.targetReplaceVersion)
    },

    // ── APPROVE & FREEZE SHA-256 (CELERY BACKGROUND) ─
    stopApprovalBgPoll() {
      if (this._approvalBgTimer) {
        clearInterval(this._approvalBgTimer)
        this._approvalBgTimer = null
      }
    },

    syncApprovalBgPoll() {
      if (this.activeApprovalJob?.is_active && this.exam?.id && !this.exam?.is_approved) {
        if (!this._approvalBgTimer) {
          this._approvalBgTimer = setInterval(() => {
            if (!this.approveConfirmDialog && this.exam?.id) this.checkActiveApprovalJob(this.exam.id)
          }, 3000)
        }
      } else {
        this.stopApprovalBgPoll()
      }
    },

    onApprovalJobUpdated({ job }) {
      this.activeApprovalJob = job?.is_active ? job : null
      this.syncApprovalBgPoll()
    },

    async onExamApprovedByJob() {
      this.activeApprovalJob = null
      this.stopApprovalBgPoll()
      await this.refreshExamDetails()
    },

    async checkActiveApprovalJob(examId) {
      if (!examId || this.exam?.is_approved) {
        this.activeApprovalJob = null
        this.stopApprovalBgPoll()
        return
      }
      try {
        const res = await examApprovalJobService.getStatus(examId, { includeEligible: false })
        this.activeApprovalJob = res?.active_job || null
        if (res?.is_approved && !this.exam?.is_approved) {
          this.stopApprovalBgPoll()
          await this.refreshExamDetails()
          return
        }
        this.syncApprovalBgPoll()
      } catch (err) {
        console.warn('تعذر التحقق من مهمة الاعتماد الخلفية:', err)
      }
    },

    // ── ROLLBACK IMPORT BATCH ────────────────────────
    openRollbackBatchDialog(batch) {
      if (this.isApprovalLocked) {
        if (this.$alert) {
          this.$alert('warning', { message: 'لا يمكن التراجع عن الدفعة أثناء تنفيذ مهمة الاعتماد أو بعد اكتمالها.' })
        }
        return
      }
      this.targetBatch = batch
      this.rollbackBatchDialog = true
    },

    async performRollbackBatch() {
      if (!this.targetBatch || !this.exam?.id) return
      this.rollbackLoading = true
      try {
        const res = await examsService.rollbackReadyModelsBatch(this.exam.id, this.targetBatch.id)
        this.rollbackBatchDialog = false
        if (res?.exam_deleted) {
          this.activeApprovalJob = null
          this.stopApprovalBgPoll()
          this.exam = null
          this.selectedExamId = null
          const q = { ...this.$route.query }
          delete q.examId
          delete q.id
          this.$router.replace({ query: q }).catch(() => {})
        } else {
          await this.refreshExamDetails()
        }
        if (this.$alert) {
          this.$alert('success', { message: res?.message || 'تم التراجع عن الدفعة وحذف نماذجها بنجاح' })
        }
      } catch (err) {
        const msg = err?.response?.data?.message || err?.response?.data?.error || 'فشل التراجع عن الدفعة'
        if (this.$alert) {
          this.$alert('errorData', { message: msg })
        }
      } finally {
        this.rollbackLoading = false
        this.targetBatch = null
      }
    },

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
      this.filterInstituteCurriculum = null
      this.filterInstituteSubject = null
      this.filterSubject = null
      this.selectedExamId = null
      this.exam = null
    },

    onCollegeChange() {
      this.filterDepartment = null
      this.filterSpecialization = null
      this.filterSemesterSubject = null
      this.selectedExamId = null
      this.exam = null
    },

    onStageChange() {
      this.filterClassTrack = null
      this.filterSubject = null
      this.selectedExamId = null
      this.exam = null
    },

    resetFilters() {
      this.filterInstitutionType = null
      this.filterCollege = null
      this.filterDepartment = null
      this.filterSpecialization = null
      this.filterSemesterSubject = null
      this.filterInstituteField = null
      this.filterInstituteEducationSystem = null
      this.filterInstituteSpecialization = null
      this.filterInstituteCurriculum = null
      this.filterInstituteSubject = null
      this.filterStage = null
      this.filterClassTrack = null
      this.filterSubject = null
      this.selectedExamId = null
      this.exam = null
      this.error = null
      this.versionSearch = ''
      this.versionsPage = 1
      this.$refs.filterForm?.resetValidation()
      if (this.$route.query.examId || this.$route.query.id) {
        const q = { ...this.$route.query }
        delete q.examId
        delete q.id
        this.$router.replace({ query: q }).catch(() => {})
      }
    },

    // ── LOAD ─────────────────────────────────────────
    async refreshExamDetails() {
      if (!this.exam?.id) return
      const updated = await examsService.getExamModelsDetails(this.exam.id, { include_questions: false })
      this.exam = updated
      if (this.previewVersionIdx >= (updated?.versions?.length || 0)) {
        this.previewVersionIdx = Math.max(0, (updated?.versions?.length || 1) - 1)
      }
      if (this.previewDialog && this.previewVersion) {
        await this.ensureVersionQuestionsLoaded(this.previewVersion, true)
      }
    },

    async loadData(overrideExamId = null) {
      let examId = overrideExamId

      if (!examId) {
        const routeId = this.$route.params.id || this.$route.query.id || this.$route.query.examId
        if (routeId) examId = Number(routeId)
      }

      if (!examId || isNaN(examId)) {
        this.exam = null
        this.selectedExamId = null
        this.loading = false
        return
      }

      // If already loaded or currently loading the same exam, skip duplicate fetch
      if (
        (this.exam && Number(this.exam.id) === Number(examId) && !this.loading)
        || Number(this._loadingExamId) === Number(examId)
      ) {
        return
      }

      this._loadingExamId = examId
      this.loading = true
      this.error = null
      this.selectedExamId = examId

      // Update URL query silently so refresh preserves selection without re-rendering layout
      if (this.$route.query.examId != examId && this.$route.query.id != examId) {
        this.$router.replace({ query: { ...this.$route.query, examId } }).catch(() => {})
      }

      try {
        const examDetails = await examsService.getExamModelsDetails(examId, { include_questions: false })
        this.exam = examDetails
        this.versionSearch = ''
        this.versionsPage = 1
        this.previewVersionIdx = 0
        if (this.$refs.modelsTableRef?.resetPagination) {
          this.$refs.modelsTableRef.resetPagination()
        }
        this.checkActiveApprovalJob(examId)
      } catch (err) {
        console.error('فشل تحميل بيانات النماذج:', err)
        this.error = 'فشل تحميل بيانات الاختبار. تأكد من صحة الرابط وأن الاختبار موجود.'
      } finally {
        this._loadingExamId = null
        this.loading = false
      }
    },

    // ── SHUFFLE & SAVE (Bank-Generated Only) ─────────
    async shuffleAndSave(version) {
      if (this.isImportedModels || this.exam?.is_approved) return
      this.shufflingVersionId = version.id
      try {
        await examsService.shuffleModelQuestions({ versionId: version.id })
        await this.refreshExamDetails()
        if (this.$alert) {
          this.$alert('success', { message: `تم خلط وترتيب أسئلة نموذج ${version.versionCode} بنجاح` })
        }
      } catch (err) {
        const msg = err?.response?.data?.error || 'فشل حفظ الترتيب الجديد'
        if (this.$alert) {
          this.$alert('errorData', { message: msg })
        }
        console.error(err)
      } finally {
        this.shufflingVersionId = null
      }
    },

    // ── MOVE QUESTION (Bank-Generated Only) ──────────
    async moveQuestion(vIdx, qIdx, direction) {
      if (this.isImportedModels || this.exam?.is_approved) return
      const newIdx = qIdx + direction
      const questions = [...this.exam.versions[vIdx].questions]
      if (newIdx < 0 || newIdx >= questions.length) return;
      [questions[qIdx], questions[newIdx]] = [questions[newIdx], questions[qIdx]]
      try {
        await examsService.reorderModelQuestions({
          orders: [
            { orderId: questions[qIdx].orderId, orderIndex: qIdx + 1 },
            { orderId: questions[newIdx].orderId, orderIndex: newIdx + 1 }
          ]
        })
        this.exam.versions[vIdx].questions = questions.map((q, i) => ({ ...q, orderIndex: i + 1 }))
      } catch (err) {
        const msg = err?.response?.data?.error || 'فشل تحديث ترتيب السؤال'
        if (this.$alert) {
          this.$alert('errorData', { message: msg })
        }
        console.error(err)
      }
    },

    // ── DELETE VERSION ───────────────────────────────
    openDeleteVersionDialog(version) {
      this.targetVersion = version
      this.deleteVersionDialog = true
    },

    async performDeleteVersion() {
      if (!this.targetVersion) return
      this.deleteLoading = true
      try {
        if (this.isImportedModels) {
          await examsService.deleteReadyModelVersion(this.exam.id, this.targetVersion.id)
        } else {
          await examsService.deleteExamVersion(this.targetVersion.id)
        }
        await this.refreshExamDetails()
        if (this.$alert) {
          this.$alert('success', { message: 'تم حذف النموذج بنجاح' })
        }
      } catch (err) {
        const msg = err?.response?.data?.error || 'فشل حذف النموذج'
        if (this.$alert) {
          this.$alert('errorData', { message: msg })
        }
        console.error(err)
      } finally {
        this.deleteLoading = false
        this.deleteVersionDialog = false
        this.targetVersion = null
      }
    },

    // ── DELETE QUESTION (Bank-Generated Only) ────────
    openDeleteQuestionDialog(vIdx, qIdx) {
      if (this.isImportedModels || this.exam?.is_approved) return
      this.targetVersionIdx = vIdx
      this.targetQuestionIdx = qIdx
      this.deleteQuestionDialog = true
    },

    async performDeleteQuestion() {
      if (this.targetVersionIdx === null || this.targetQuestionIdx === null) return
      this.deleteLoading = true
      try {
        const q = this.exam.versions[this.targetVersionIdx].questions[this.targetQuestionIdx]
        await examsService.removeModelQuestion({ orderId: q.orderId })
        this.exam.versions[this.targetVersionIdx].questions.splice(this.targetQuestionIdx, 1)
        if (this.$alert) {
          this.$alert('success', { message: 'تم حذف السؤال من النموذج بنجاح' })
        }
      } catch (err) {
        const msg = err?.response?.data?.error || 'فشل حذف السؤال من النموذج'
        if (this.$alert) {
          this.$alert('errorData', { message: msg })
        }
        console.error(err)
      } finally {
        this.deleteLoading = false
        this.deleteQuestionDialog = false
        this.targetVersionIdx = null
        this.targetQuestionIdx = null
      }
    },

    // ── NAVIGATION ───────────────────────────────────
    goToArchive() {
      this.$router.push('/exams-archive').catch(() => {
        this.$router.push({ name: 'exams-archive' })
      })
    },

    // ── HELPERS ──────────────────────────────────────
    async applyExamFilter() {
      const res = await this.$refs.filterForm?.validate()
      if ((res && !res.valid) || !this.selectedExamId) return
      this.onExamSelected(this.selectedExamId)
    },

    onExamSelected(val) {
      if (val) {
        const id = typeof val === 'object' ? (val.id || val.value) : val
        const numId = Number(id)
        if (numId && (!this.exam || this.exam.id !== numId)) {
          this.loadData(numId)
        }
      } else {
        this.exam = null
        this.selectedExamId = null
        if (this.$route.query.examId || this.$route.query.id) {
          const q = { ...this.$route.query }
          delete q.examId
          delete q.id
          this.$router.replace({ query: q }).catch(() => {})
        }
      }
    },

    calculateTotalScore(version) {
      if (!version || !version.questions) return 0
      return version.questions.reduce((sum, q) => sum + (Number(q.assignedMark) || 0), 0)
    },

    async getImportBatchesTableData() {
      return this.importBatchesTableItems
    },

    getOptionLetter(idx) {
      const letters = ['أ', 'ب', 'ج', 'د', 'هـ', 'و']
      return letters[idx] || String.fromCharCode(65 + idx)
    },

    isPreviewTfQuestion(q) {
      const t = String(q?.questionType || '').toLowerCase()
      if (t.includes('true') || t.includes('false') || t.includes('صح') || t.includes('خطأ') || t === 'tf') {
        return true
      }
      const opts = Array.isArray(q?.options) ? q.options : []
      return opts.length === 2 && opts.some(o => ['صح', 'صواب', 'true'].includes(String(o.text || '').trim().toLowerCase()))
    },

    cleanUnitLessonLabel(q) {
      const u = String(q?.unitName || '').trim()
      const l = String(q?.lessonName || '').trim()
      const parts = []
      if (u && u !== 'عام') parts.push(u)
      if (l && l !== 'عام' && l !== u) parts.push(l)
      return parts.join(' • ')
    },

    hasMeaningfulQuestionMeta(q) {
      if (this.cleanUnitLessonLabel(q)) return true
      if (!this.isImportedModels && (q?.difficulty || q?.bloomLevel)) return true
      return false
    },

    getDifficultyColor(d) {
      if (d === 1 || d === 'easy' || d === 'سهل') return 'success'
      if (d === 2 || d === 'medium' || d === 'متوسط') return 'warning'
      if (d === 3 || d === 'hard' || d === 'صعب') return 'error'
      return 'info'
    },

    difficultyColor(profile) {
      const map = { easy: 'success', medium: 'warning', hard: 'error', mixed: 'info' }
      return map[profile] || 'info'
    },

    difficultyLabel(profile) {
      const map = { easy: 'سهل', medium: 'متوسط', hard: 'صعب', mixed: 'متوازن' }
      return map[profile] || profile
    },

    getDifficultyText(d) {
      if (d === 1 || d === 'easy') return 'سهل'
      if (d === 2 || d === 'medium') return 'متوسط'
      if (d === 3 || d === 'hard') return 'صعب'
      return d || '-'
    },

    getTypeText(type) {
      const map = {
        'Single Choice': 'اختيار واحد',
        'Multiple Choice': 'متعدد الخيارات',
        'True/False': 'صح وخطأ',
        'Essay': 'سؤال مقالي'
      }
      return map[type] || type || '-'
    },
  },
}
</script>

<style scoped>
.exam-models-page {
  color: rgb(var(--v-theme-on-surface));
}

.main-card {
  background: rgb(var(--v-theme-surface)) !important;
  border: 1px solid rgba(var(--v-border-color), 0.12);
  box-shadow: 0 2px 12px rgba(0, 0, 0, 0.03);
}

.border-subtle {
  border: 1px solid rgba(var(--v-border-color), 0.12);
}

.kpi-official-card {
  background: rgb(var(--v-theme-surface));
  transition: all 0.2s ease;
}

.kpi-official-card:hover {
  border-color: rgba(var(--v-theme-primary), 0.35);
}

.segmented-tab-bar {
  display: flex;
  gap: 6px;
  background: rgba(var(--v-theme-background), 0.8);
  border: 1px solid rgba(var(--v-border-color), 0.12);
  overflow-x: auto;
}

.segmented-tab-btn {
  padding: 8px 18px;
  border-radius: 8px;
  border: none;
  cursor: pointer;
  font-size: 0.875rem;
  color: rgba(var(--v-theme-on-surface), 0.7);
  background: transparent;
  display: flex;
  align-items: center;
  gap: 6px;
  white-space: nowrap;
  transition: all 0.18s ease;
}

.segmented-tab-btn:hover {
  background: rgba(var(--v-theme-primary), 0.06);
  color: rgb(var(--v-theme-primary));
}

.segmented-tab-btn.is-active {
  background: rgb(var(--v-theme-surface)) !important;
  color: rgb(var(--v-theme-primary)) !important;
  box-shadow: 0 1px 4px rgba(0, 0, 0, 0.08);
}

.model-question-card {
  background: rgb(var(--v-theme-surface));
  transition: border-color 0.15s ease;
}

.model-question-card:hover {
  border-color: rgba(var(--v-theme-primary), 0.3);
}

.preview-modal-shell {
  display: flex;
  flex-direction: column;
  height: 100%;
  min-height: 0;
}

.models-switcher-panel {
  background: rgba(var(--v-theme-background), 0.72);
  border: 1px solid rgba(var(--v-border-color), 0.16);
}

.models-carousel-row {
  display: flex;
  align-items: center;
  gap: 6px;
  width: 100%;
  min-width: 0;
}

.models-arrow-btn {
  width: 30px !important;
  height: 38px !important;
  border-radius: 8px !important;
}

.models-strip-track {
  display: flex;
  flex-wrap: nowrap;
  align-items: center;
  gap: 6px;
  flex: 1 1 auto;
  min-width: 0;
  overflow-x: auto;
  overflow-y: hidden;
  scroll-behavior: smooth;
  scrollbar-width: none;
  -ms-overflow-style: none;
  padding: 2px 1px;
}

.models-strip-track::-webkit-scrollbar {
  display: none;
}

.model-tile-box {
  flex: 0 0 auto;
  display: flex;
  flex-direction: column;
  align-items: flex-start;
  justify-content: center;
  gap: 1px;
  min-width: 74px;
  max-width: 108px;
  padding: 5px 9px;
  border-radius: 8px;
  border: 1px solid rgba(var(--v-border-color), 0.24);
  background: rgb(var(--v-theme-surface));
  color: rgb(var(--v-theme-on-surface));
  cursor: pointer;
  text-align: start;
  transition: border-color 0.15s ease, background-color 0.15s ease, box-shadow 0.15s ease;
}

.model-tile-box:hover {
  border-color: rgba(var(--v-theme-primary), 0.55);
  background: rgba(var(--v-theme-primary), 0.04);
}

.model-tile-box.is-active {
  border: 2px solid rgb(var(--v-theme-primary));
  background: rgba(var(--v-theme-primary), 0.09);
  color: rgb(var(--v-theme-primary));
  box-shadow: 0 2px 8px rgba(var(--v-theme-primary), 0.12);
  padding: 4px 8px;
}

.model-tile-code {
  font-size: 0.78rem;
  font-weight: 900;
  line-height: 1.2;
}

.model-tile-label {
  font-size: 0.68rem;
  font-weight: 700;
  line-height: 1.2;
  opacity: 0.86;
  max-width: 100%;
  white-space: nowrap;
}

.preview-toolbar-card {
  background: rgba(var(--v-theme-surface), 1);
  border: 1px solid rgba(var(--v-border-color), 0.16);
}

.preview-filter-pills {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  background: rgba(var(--v-theme-on-surface), 0.05);
  border: 1px solid rgba(var(--v-border-color), 0.14);
}

.preview-filter-pill {
  padding: 4px 11px;
  border-radius: 7px;
  font-size: 0.75rem;
  font-weight: 700;
  color: rgba(var(--v-theme-on-surface), 0.72);
  background: transparent;
  border: none;
  cursor: pointer;
  transition: all 0.16s ease;
}

.preview-filter-pill.is-active {
  background: rgb(var(--v-theme-surface));
  color: rgb(var(--v-theme-primary));
  box-shadow: 0 1px 4px rgba(0, 0, 0, 0.08);
}

.preview-questions-scroll {
  flex: 1 1 auto;
  min-height: 200px;
  overflow-y: auto;
  padding-inline-end: 6px;
}

.gap-1 { gap: 4px; }

.preview-section-banner {
  display: flex;
  align-items: center;
  gap: 8px;
  padding: 8px 14px;
  border-radius: 10px;
  background: #f1f5f9;
  border: 1px solid #cbd5e1;
  border-inline-start: 4px solid #475569;
  color: #1e293b;
  font-size: 0.82rem;
  font-weight: 800;
  margin-top: 4px;
}

.preview-q-card {
  background: rgb(var(--v-theme-surface));
  border: 1px solid rgba(var(--v-border-color), 0.16);
  transition: border-color 0.15s ease;
}

.preview-q-card:hover {
  border-color: rgba(var(--v-theme-primary), 0.35);
}

.preview-q-num {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  min-width: 26px;
  height: 26px;
  border-radius: 8px;
  background: rgba(var(--v-theme-primary), 0.12);
  color: rgb(var(--v-theme-primary));
  font-weight: 900;
  font-size: 0.78rem;
  font-family: ui-monospace, SFMono-Regular, Menlo, monospace;
}

.preview-q-text {
  font-size: 0.94rem;
  font-weight: 700;
  color: rgb(var(--v-theme-on-surface));
  line-height: 1.75;
}

.preview-meta-tag {
  font-size: 0.7rem;
  font-weight: 700;
  color: #64748b;
  background: #f1f5f9;
  padding: 1px 7px;
  border-radius: 5px;
}

.preview-type-pill {
  font-size: 0.7rem;
  font-weight: 700;
  color: #475569;
  background: #f1f5f9;
  border: 1px solid #e2e8f0;
  padding: 2px 8px;
  border-radius: 6px;
  white-space: nowrap;
}

.preview-mark-pill {
  font-size: 0.72rem;
  font-weight: 800;
  color: rgb(var(--v-theme-primary));
  background: rgba(var(--v-theme-primary), 0.08);
  padding: 2px 9px;
  border-radius: 6px;
  white-space: nowrap;
}

.preview-tf-pill {
  display: inline-flex;
  align-items: center;
  gap: 7px;
  padding: 5px 14px;
  border-radius: 9px;
  border: 1px solid rgba(var(--v-border-color), 0.2);
  background: rgba(var(--v-theme-background), 0.65);
  min-width: 110px;
}

.preview-mcq-grid {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 8px;
}

.preview-mcq-item {
  display: flex;
  align-items: center;
  gap: 8px;
  padding: 6px 10px;
  border-radius: 9px;
  border: 1px solid rgba(var(--v-border-color), 0.18);
  background: rgba(var(--v-theme-background), 0.55);
}

.preview-opt-badge {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  width: 22px;
  height: 22px;
  border-radius: 6px;
  background: #e2e8f0;
  color: #334155;
  font-weight: 900;
  font-size: 0.72rem;
  flex-shrink: 0;
}

.preview-opt-badge.is-correct-badge {
  background: rgb(var(--v-theme-success));
  color: #ffffff;
}

.is-correct-option {
  background: rgba(var(--v-theme-success), 0.09) !important;
  border-color: rgb(var(--v-theme-success)) !important;
}

.quran-friendly-text {
  line-height: 1.85;
  white-space: pre-wrap;
}

.preview-question-img {
  max-width: 100%;
  max-height: 240px;
  object-fit: contain;
  display: block;
}

@media (max-width: 720px) {
  .preview-mcq-grid {
    grid-template-columns: 1fr;
  }
}

.preview-option-img {
  max-width: 180px;
  max-height: 110px;
  object-fit: contain;
  display: block;
}

.em-batches-table :deep(tbody tr td) {
  padding-block: 8px !important;
  height: auto !important;
  vertical-align: middle;
}

.gap-2 { gap: 8px; }
.gap-3 { gap: 12px; }
.gap-4 { gap: 16px; }
</style>
