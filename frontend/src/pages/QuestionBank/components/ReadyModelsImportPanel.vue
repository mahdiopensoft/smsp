<template>
  <div class="ready-models-import-panel">
    <ReadyModelsImportJobBanner :job="activeImportJob" @dismiss="activeImportJob = null" />
    <v-row class="align-stretch">
      <!-- Right Sidebar: Exam Metadata & Upload Mode -->
      <v-col cols="12" md="4" lg="4">
        <v-card rounded="xl" variant="outlined" class="pa-4 pa-md-5 h-100 bg-surface border">
          <div class="d-flex align-center gap-2 mb-4 pb-3 border-b">
            <v-icon color="primary" size="20">mdi-file-cog-outline</v-icon>
            <h4 class="text-subtitle-2 font-weight-black mb-0">
              {{ activeAppendExamId ? 'إعدادات الاختبار المستهدف (تُورَّث تلقائياً)' : 'بيانات الاختبار الجاهز' }}
            </h4>
          </div>

          <template v-if="activeAppendExamId">
            <v-alert
              :type="appendExamDetails?.is_approved ? 'error' : 'info'"
              variant="tonal"
              density="compact"
              class="mb-3 rounded-lg text-caption"
            >
              <template v-if="appendExamDetails?.is_approved">
                هذا الاختبار <strong>معتمد ومجمّد</strong> حالياً؛ يجب إلغاء اعتماده من «أرشيف الاختبارات» قبل إلحاق نماذج جديدة.
              </template>
              <template v-else>
                ستُضاف النماذج المرفوعة كدفعة جديدة على نفس الاختبار <strong>بنفس إعداداته</strong> وبترقيم تسلسلي متصل.
              </template>
            </v-alert>

            <v-card variant="tonal" color="primary" rounded="xl" class="pa-3 mb-3 text-caption">
              <div class="font-weight-black text-body-2 mb-2">
                {{ appendExamDetails?.title || appendExamTitle || `الاختبار #${activeAppendExamId}` }}
              </div>
              <div class="d-flex flex-column gap-1">
                <div v-if="appendExamDetails?.subjectName"><strong>المادة:</strong> {{ appendExamDetails.subjectName }}</div>
                <div v-if="appendExamDetails?.classTrackName"><strong>الصف/المسار:</strong> {{ appendExamDetails.classTrackName }}</div>
                <div v-if="appendExamDetails?.yearName"><strong>العام الدراسي:</strong> {{ appendExamDetails.yearName }}</div>
                <div v-if="appendExamDetails?.total_marks"><strong>الدرجة الكلية المعتمدة:</strong> {{ appendExamDetails.total_marks }} درجة</div>
                <div>
                  <strong>النماذج الموجودة حالياً:</strong>
                  {{ existingDbVersions.length }} نموذج
                  <span v-if="existingDbVersions.length" class="font-mono">
                    ({{ existingDbVersions.slice(0, 6).map(v => v.versionCode).join('، ') }}{{ existingDbVersions.length > 6 ? '...' : '' }})
                  </span>
                </div>
                <div>
                  <strong>التسلسل القادم:</strong>
                  <span class="font-mono font-weight-bold">#{{ nextAppendSequence }}</span>
                </div>
              </div>
            </v-card>

            <custom-btn
              type="show"
              label="إلغاء الإلحاق وإنشاء اختبار جديد مستقل"
              icon="mdi-close-circle-outline"
              color="medium-emphasis"
              variant="text"
              v-if="localAppendExamId"
              class="mb-3 font-weight-bold"
              block
              :click="exitLocalAppendMode"
            />
          </template>

          <template v-else>
            <!-- Institution Type Selector -->
            <div class="mb-3">
              <v-btn-toggle
                v-model="meta.institution_type"
                mandatory
                color="primary"
                variant="outlined"
                density="compact"
                rounded="lg"
                class="w-100 d-flex"
                @update:model-value="onInstitutionChange"
              >
                <v-btn value="school" class="flex-grow-1 font-weight-bold text-caption px-2" style="min-width: 0;">مدرسي</v-btn>
                <v-btn value="university" class="flex-grow-1 font-weight-bold text-caption px-2" style="min-width: 0;">جامعي</v-btn>
                <v-btn value="institute" class="flex-grow-1 font-weight-bold text-caption px-2" style="min-width: 0;">معاهد</v-btn>
              </v-btn-toggle>
            </div>

            <v-row dense>
              <auto-list
                v-model="meta.year"
                name="AcademicYear"
                label="العام الدراسي"
                cols="12"
                :add="false"
                :rules="[$required]"
              />

              <!-- School Hierarchy -->
              <template v-if="meta.institution_type === 'school'">
                <auto-list
                  v-model="meta.stage"
                  name="Stage"
                  label="المرحلة الدراسية"
                  cols="12"
                  :add="false"
                  @update:model-value="onStageChange"
                />
                <auto-list
                  :key="`rm-ct-${meta.stage || 'none'}`"
                  v-model="meta.class_track"
                  name="ClassTrackByStage"
                  :param="meta.stage"
                  label="الصف والمسار"
                  cols="12"
                  :add="false"
                  :disabled="!meta.stage"
                  @update:model-value="meta.subject = null"
                />
                <auto-list
                  :key="`rm-subj-${meta.stage || 'none'}-${meta.class_track || 'none'}`"
                  v-model="meta.subject"
                  name="SchoolSubject"
                  :param="schoolSubjectParam"
                  label="المادة الدراسية"
                  cols="12"
                  :add="false"
                  :rules="[$required]"
                />
              </template>

              <!-- University Hierarchy -->
              <template v-else-if="meta.institution_type === 'university'">
                <auto-list
                  v-model="meta.college"
                  name="College"
                  label="الكلية الجامعية"
                  cols="12"
                  :add="false"
                  @update:model-value="() => { meta.department = null; meta.specialization = null; meta.semester_subject = null; }"
                />
                <auto-list
                  v-model="meta.department"
                  name="DepartmentByCollege"
                  :param="meta.college"
                  label="القسم الأكاديمي"
                  cols="12"
                  :add="false"
                  :disabled="!meta.college"
                  @update:model-value="() => { meta.specialization = null; meta.semester_subject = null; }"
                />
                <auto-list
                  v-model="meta.specialization"
                  name="Specialization"
                  :param="meta.department"
                  label="التخصص"
                  cols="12"
                  :add="false"
                  :disabled="!meta.department"
                  @update:model-value="meta.semester_subject = null"
                />
                <auto-list
                  v-model="meta.semester_subject"
                  name="SemesterSubject"
                  :param="meta.specialization"
                  label="المقرر الدراسي"
                  cols="12"
                  :add="false"
                  :rules="[$required]"
                />
              </template>

              <!-- Institute Hierarchy -->
              <template v-else>
                <auto-list
                  v-model="meta.institute_field"
                  name="InstituteField"
                  label="المجال المهني"
                  cols="12"
                  :add="false"
                  @update:model-value="() => { meta.institute_edu_system = null; meta.institute_spec = null; meta.institute_curriculum = null; meta.institute_subject = null; }"
                />
                <auto-list
                  v-model="meta.institute_edu_system"
                  name="InstituteEducationSystem"
                  :param="meta.institute_field"
                  label="نظام التعليم"
                  cols="12"
                  :add="false"
                  :disabled="!meta.institute_field"
                />
                <auto-list
                  v-model="meta.institute_spec"
                  name="InstituteSpecialization"
                  :param="instituteSpecParam"
                  label="التخصص المهني"
                  cols="12"
                  :add="false"
                  :disabled="!meta.institute_edu_system"
                />
                <auto-list
                  v-model="meta.institute_curriculum"
                  name="InstituteCurriculum"
                  :param="meta.institute_spec"
                  label="الخطة الدراسية"
                  cols="12"
                  :add="false"
                  :disabled="!meta.institute_spec"
                />
                <auto-list
                  v-model="meta.institute_subject"
                  name="InstituteSubject"
                  :param="meta.institute_curriculum"
                  label="المادة التدريبية"
                  cols="12"
                  :add="false"
                  :rules="[$required]"
                  :disabled="!meta.institute_curriculum"
                />
              </template>

              <v-col cols="12" class="pt-2">
                <v-text-field
                  v-model="meta.title"
                  label="عنوان الاختبار (اختياري)" :maxlength="255" :counter="255" :rules="[$max_length(255)]"
                  placeholder="يُولَّد تلقائياً عند تركه فارغاً"
                  variant="outlined"
                  density="compact"
                  rounded="lg"
                  hide-details="auto"
                  class="rm-clean-field"
                  @update:model-value="autoFilledTitle = false"
                />
              </v-col>

              <v-col cols="12" class="pt-3">
                <v-text-field
                  v-model.number="meta.total_marks"
                  type="number"
                  min="1"
                  max="1000"
                  :rules="[v => v === null || v === '' || (Number(v) >= 1 && Number(v) <= 1000) || 'الدرجة الكلية يجب أن تكون بين 1 و 1000']"
                  label="الدرجة الكلية (تُحسب تلقائياً)"
                  placeholder="تُحسب من الملفات..."
                  variant="outlined"
                  density="compact"
                  rounded="lg"
                  hide-details="auto"
                  clearable
                  class="rm-clean-field"
                  @update:model-value="() => { autoFilledTotalMarks = false; recomputeLocalAudit() }"
                />
                <div v-if="computedMarksSummaryText" class="text-caption text-medium-emphasis mt-1">
                  المحسوب تلقائياً من النماذج: <strong>{{ computedMarksSummaryText }}</strong>
                </div>
              </v-col>

              <!-- Hard Block when an Approved Exam already exists for same Year + Subject (+ Track) -->
              <v-col v-if="hasApprovedExamBlock" cols="12" class="pt-3">
                <v-alert
                  type="error"
                  variant="tonal"
                  density="compact"
                  rounded="xl"
                  class="text-caption"
                >
                  <div class="font-weight-black mb-1">
                    لا يمكن استيراد أو حفظ اختبار جديد: يوجد اختبار معتمد مسبقاً لهذه المادة ({{ existingApprovedMatches[0].models_count }} نموذج)
                  </div>
                  <div class="text-medium-emphasis mb-2">
                    {{ existingApprovedMatches[0].title }} — الدرجة: {{ existingApprovedMatches[0].total_marks }} (معتمد ومجمّد)
                  </div>
                  <custom-btn
                    type="show"
                    label="عرض الاختبار المعتمد"
                    icon="mdi-open-in-new"
                    color="error"
                    variant="outlined"
                    class="font-weight-bold"
                    :click="() => $router.push({ path: '/exams-models', query: { examId: existingApprovedMatches[0].id } })"
                  />
                </v-alert>
              </v-col>

              <!-- Smart Duplicate-Exam Guard: detects existing draft Ready-Made exams for same Year + Subject -->
              <v-col v-if="existingDraftMatches.length > 0 && !hasApprovedExamBlock" cols="12" class="pt-3">
                <v-alert
                  type="warning"
                  variant="tonal"
                  density="compact"
                  rounded="xl"
                  class="text-caption"
                >
                  <div class="font-weight-black mb-1">
                    تنبيه: يوجد اختبار نماذج جاهزة مسوّدة مسبقاً لهذه المادة!
                  </div>
                  <div
                    v-for="ex in existingDraftMatches"
                    :key="ex.id"
                    class="mt-2 pt-2 border-t"
                  >
                    <div class="font-weight-bold text-body-2">{{ ex.title }}</div>
                    <div class="text-medium-emphasis mb-1">
                      {{ ex.models_count }} نموذج ({{ ex.version_codes.slice(0, 4).join('، ') }}{{ ex.version_codes.length > 4 ? '...' : '' }}) • الدرجة: {{ ex.total_marks }}
                    </div>
                    <custom-btn
                      type="show"
                      label="إلحاق النماذج لهذا الاختبار (بنفس إعداداته)"
                      icon="mdi-playlist-plus"
                      color="warning"
                      variant="flat"
                      class="font-weight-bold"
                      block
                      :click="() => { switchToAppendExam(ex) }"
                    />
                  </div>
                </v-alert>
              </v-col>
            </v-row>
          </template>

          <!-- Model Code Prefix Preference (M01 vs PAT01) -->
          <div class="mt-4 pt-3 border-t">
            <div class="d-flex align-center justify-space-between mb-2">
              <div class="text-caption font-weight-bold text-medium-emphasis">
                نمط ترميز النماذج:
              </div>
              <v-chip
                v-if="isCodePrefixLocked"
                size="x-small"
                color="info"
                variant="tonal"
                class="font-weight-medium"
                prepend-icon="mdi-lock-outline"
              >
                مطابق للاختبار ({{ codePrefix }})
              </v-chip>
            </div>
            <v-btn-toggle
              v-model="codePrefix"
              mandatory
              :disabled="isCodePrefixLocked"
              color="primary"
              variant="outlined"
              density="compact"
              rounded="lg"
              class="w-100 d-flex"
              @update:model-value="applyCodePrefixToAllStaged"
            >
              <v-btn value="M" class="flex-grow-1 font-weight-bold font-mono text-caption px-2" style="min-width: 0;">
                M01, M02
              </v-btn>
              <v-btn value="PAT" class="flex-grow-1 font-weight-bold font-mono text-caption px-2" style="min-width: 0;">
                PAT01, PAT02
              </v-btn>
            </v-btn-toggle>
            <div v-if="isCodePrefixLocked" class="text-caption text-medium-emphasis mt-1">
              مقفول تلقائياً لمطابقة ترميز النماذج الموجودة في الاختبار المستهدف.
            </div>
          </div>
        </v-card>
      </v-col>

      <!-- Main Workspace: Upload Mode + Dropzone + Staging Queue + Validation Report -->
      <v-col cols="12" md="8" lg="8">
        <v-card rounded="xl" variant="outlined" class="pa-5 bg-surface border h-100 d-flex flex-column justify-space-between">
          <div>
            <!-- Guide & Official Excel Templates Strip above Delivery Method -->
            <div class="d-flex align-center justify-space-between flex-wrap gap-2 pb-3 mb-4 border-b">
              <div class="d-flex align-center gap-2">
                <v-icon color="teal-darken-1" size="20">mdi-file-excel-box</v-icon>
                <span class="text-subtitle-2 font-weight-black">القوالب ودليل التجهيز</span>
                <v-chip
                  v-if="activeAppendExamId"
                  size="x-small"
                  color="primary"
                  variant="tonal"
                  class="font-weight-bold font-mono"
                >
                  إلحاق بالاختبار #{{ activeAppendExamId }}
                </v-chip>
              </div>
              <div class="d-flex align-center gap-2 flex-wrap">
                <custom-btn
                  type="show"
                  label="دليل التجهيز والصور"
                  icon="mdi-book-information-variant"
                  color="primary"
                  variant="outlined"
                  class="font-weight-bold"
                  :click="() => { guideDialog = true }"
                />
                <custom-btn
                  type="show"
                  label="قالب نموذج واحد"
                  icon="mdi-download"
                  variant="tonal"
                  color="primary"
                  class="font-weight-bold"
                  :loading="downloadingTemplate === 'single'"
                  :click="() => downloadTemplate('single')"
                />
                <custom-btn
                  type="show"
                  label="قالب متعدد الشيتات"
                  icon="mdi-microsoft-excel"
                  variant="tonal"
                  color="primary"
                  class="font-weight-bold"
                  :loading="downloadingTemplate === 'multi_sheet'"
                  :click="() => downloadTemplate('multi_sheet')"
                />
              </div>
            </div>

            <!-- Upload Mode Selector -->
            <div class="mb-4">
              <div class="text-caption font-weight-bold text-medium-emphasis mb-2">طريقة تسليم النماذج:</div>
              <v-btn-toggle
                v-model="uploadTab"
                mandatory
                color="primary"
                variant="outlined"
                density="compact"
                rounded="lg"
                class="w-100 delivery-mode-toggle"
              >
                <v-btn value="archive" class="flex-grow-1 font-weight-bold text-caption" prepend-icon="mdi-folder-zip-outline">
                  ملفات أو أرشيف مضغوط (ZIP / RAR / 7z / Excel)
                </v-btn>
                <v-btn value="folder" class="flex-grow-1 font-weight-bold text-caption" prepend-icon="mdi-folder-open-outline">
                  مجلد مفتوح (مادة كاملة أو نموذج)
                </v-btn>
              </v-btn-toggle>
            </div>

            <!-- Hidden File & Directory Inputs (placed outside dropzone so programmatic .click() never bubbles to onDropzoneClick) -->
            <input
              ref="excelInput"
              type="file"
              accept=".zip,.rar,.7z,.tar,.gz,.tgz,.bz2,.xz,.xlsx,.xlsm,.xls"
              multiple
              class="d-none"
              @change="onFilesSelected"
            />
            <input
              ref="folderInput"
              type="file"
              webkitdirectory
              directory
              multiple
              class="d-none"
              @change="onFolderSelected"
            />

            <!-- Persistent Dropzone matching active tab -->
            <div
              class="ready-dropzone pa-5 rounded-xl text-center mb-4 cursor-pointer"
              :class="{ 'is-dragover': isDragOver }"
              @click="onDropzoneClick"
              @dragover.prevent="isDragOver = true"
              @dragleave.prevent="isDragOver = false"
              @drop.prevent="onFilesDropped"
            >

              <v-progress-circular v-if="parsing" indeterminate color="primary" size="36" class="mb-2" />
              <v-icon v-else size="38" color="primary" class="mb-2">
                {{ uploadTab === 'folder' ? 'mdi-folder-upload-outline' : (stagedModels.length ? 'mdi-file-plus-outline' : 'mdi-cloud-upload-outline') }}
              </v-icon>

              <div class="text-subtitle-2 font-weight-black">
                {{
                  parsing
                    ? 'جاري قراءة الملفات واستخراج النصوص ودمج الصور وتدقيق النماذج...'
                    : uploadTab === 'folder'
                      ? 'اختر مجلد المادة كاملاً (يحتوي PAT 1..30) أو مجلد نموذج واحد مع الصور'
                      : stagedModels.length
                        ? 'انقر أو اسحب لإضافة ملفات Excel أو أرشيف مضغوط (تبقى النماذج السابقة محفوظة في السلة)'
                        : 'اسحب أرشيف مضغوط أو ملفات Excel هنا — يكتشف النوع تلقائياً'
                }}
              </div>

              <div class="text-caption text-medium-emphasis mt-1">
                {{
                  uploadTab === 'folder'
                    ? 'يدعم رفع مجلد مادة كاملة أو نموذج منفرد مع الدمج التلقائي لصور العلوم والخرائط والحفظ (مادة واحدة فقط لكل اختبار)'
                    : 'يكتشف تلقائياً: ZIP / RAR / 7z / TAR، ملف منفرد أو عدة ملفات، متعدد الشيتات، أو شيت واحد بعمود النموذج (مادة واحدة فقط لكل اختبار)'
                }}
              </div>

              <!-- Single Clear Primary Button matching active tab -->
              <div v-if="!parsing" class="d-flex justify-center align-center gap-2 mt-3 flex-wrap" @click.stop>
                <custom-btn
                  v-if="uploadTab === 'archive'"
                  type="show"
                  label="اختيار ملف مضغوط أو Excel"
                  icon="mdi-folder-zip-outline"
                  color="info"
                  variant="flat"
                  class="font-weight-bold ready-primary-btn"
                  :click="triggerExcelPicker"
                />
                <custom-btn
                  v-else
                  type="show"
                  label="اختيار مجلد المادة أو النموذج"
                  icon="mdi-folder-open-outline"
                  color="primary"
                  variant="flat"
                  class="font-weight-bold ready-primary-btn"
                  :click="triggerFolderPicker"
                />
              </div>
            </div>

            <!-- Saved Batch Success Banner (stays on screen so user can upload next subject) -->
            <v-alert
              v-if="lastSavedExam"
              type="success"
              variant="tonal"
              density="compact"
              closable
              rounded="lg"
              class="mb-3 text-caption"
              @click:close="lastSavedExam = null"
            >
              <div class="d-flex align-center justify-space-between flex-wrap gap-2">
                <span>
                  تم حفظ <strong>({{ lastSavedExam.count }})</strong> نموذجاً بنجاح لـ <strong>«{{ lastSavedExam.title }}»</strong> — يمكنك الآن رفع مادة أخرى مباشرةً.
                </span>
                <v-btn
                  size="x-small"
                  color="success"
                  variant="outlined"
                  rounded="lg"
                  prepend-icon="mdi-open-in-new"
                  @click="$router.push({ path: '/exams-models', query: { examId: lastSavedExam.id } })"
                >
                  عرض النماذج
                </v-btn>
              </div>
            </v-alert>

            <!-- Rejected Foreign / Invalid Files Alerts -->
            <v-alert
              v-for="(rf, idx) in rejectedFiles"
              :key="'rf-' + idx"
              type="error"
              variant="tonal"
              density="compact"
              closable
              class="mb-3 rounded-xl text-caption font-weight-bold"
              @click:close="rejectedFiles.splice(idx, 1)"
            >
              {{ rf.message }}
            </v-alert>

            <!-- Smart Auto-Detect Info Alerts -->
            <v-alert
              v-for="(notice, idx) in autoDetectedNotices"
              :key="'ad-' + idx"
              type="info"
              variant="tonal"
              density="compact"
              closable
              class="mb-3 rounded-xl text-caption font-weight-bold"
              icon="mdi-auto-fix"
              @click:close="autoDetectedNotices.splice(idx, 1)"
            >
              {{ notice }}
            </v-alert>

            <!-- Unified KPI Summary Cards -->
            <template v-if="stagedModels.length > 0">
              <v-row dense class="mb-4">
                <v-col cols="6" sm="3">
                  <div class="kpi-official-card pa-4 rounded-xl border-subtle">
                    <div class="d-flex align-center justify-space-between mb-1">
                      <span class="text-caption font-weight-bold text-medium-emphasis">النماذج في السلة</span>
                      <v-avatar size="32" color="primary" variant="tonal" class="rounded-lg">
                        <v-icon size="18">mdi-file-multiple-outline</v-icon>
                      </v-avatar>
                    </div>
                    <div class="text-h5 font-weight-black text-primary">{{ auditSummary.models_count }}</div>
                  </div>
                </v-col>
                <v-col cols="6" sm="3">
                  <div class="kpi-official-card pa-4 rounded-xl border-subtle">
                    <div class="d-flex align-center justify-space-between mb-1">
                      <span class="text-caption font-weight-bold text-medium-emphasis">إجمالي الأسئلة</span>
                      <v-avatar size="32" color="info" variant="tonal" class="rounded-lg">
                        <v-icon size="18">mdi-format-list-numbered</v-icon>
                      </v-avatar>
                    </div>
                    <div class="text-h5 font-weight-black">{{ auditSummary.total_questions }}</div>
                  </div>
                </v-col>
                <v-col cols="6" sm="3">
                  <div class="kpi-official-card pa-4 rounded-xl border-subtle">
                    <div class="d-flex align-center justify-space-between mb-1">
                      <span class="text-caption font-weight-bold text-medium-emphasis">الصور المستخرجة</span>
                      <v-avatar size="32" color="indigo" variant="tonal" class="rounded-lg">
                        <v-icon size="18">mdi-image-multiple-outline</v-icon>
                      </v-avatar>
                    </div>
                    <div class="text-h5 font-weight-black text-indigo">{{ auditSummary.total_images }}</div>
                  </div>
                </v-col>
                <v-col cols="6" sm="3">
                  <div class="kpi-official-card pa-4 rounded-xl border-subtle">
                    <div class="d-flex align-center justify-space-between mb-1">
                      <span class="text-caption font-weight-bold text-medium-emphasis">الأخطاء / التنبيهات</span>
                      <v-avatar
                        size="32"
                        :color="auditSummary.total_errors > 0 ? 'error' : (auditSummary.total_warnings > 0 ? 'warning' : 'success')"
                        variant="tonal"
                        class="rounded-lg"
                      >
                        <v-icon size="18">
                          {{ auditSummary.total_errors > 0 ? 'mdi-alert-octagon-outline' : (auditSummary.total_warnings > 0 ? 'mdi-alert-outline' : 'mdi-check-decagram-outline') }}
                        </v-icon>
                      </v-avatar>
                    </div>
                    <div
                      class="text-subtitle-1 font-weight-black d-flex align-center gap-2 flex-wrap mt-1"
                      :class="auditSummary.total_errors > 0 ? 'text-error' : (auditSummary.total_warnings > 0 ? 'text-warning' : 'text-success')"
                    >
                      <span>{{ auditSummary.total_errors }} خطأ</span>
                      <span class="text-medium-emphasis">•</span>
                      <span>{{ auditSummary.total_warnings }} تنبيه</span>
                    </div>
                  </div>
                </v-col>
              </v-row>

              <!-- Smart Subject Mismatch Alert (File/Sheet vs Selected Subject) -->
              <v-alert
                v-if="subjectMismatchWarning"
                type="error"
                variant="tonal"
                density="compact"
                class="mb-3 rounded-xl text-caption font-weight-bold"
                prepend-icon="mdi-book-alert-outline"
              >
                {{ subjectMismatchWarning.message }}
              </v-alert>

              <!-- Global Errors / Warnings -->
              <v-alert
                v-if="auditSummary.question_errors_count > 0"
                type="error"
                variant="tonal"
                density="compact"
                class="mb-3 rounded-xl text-caption font-weight-bold"
              >
                يوجد ({{ auditSummary.question_errors_count }}) خطأ داخل أسئلة النماذج يمنع الحفظ. افتح «معاينة» على النموذج المعني لمراجعة موضع الخلل وتصحيح الملف.
              </v-alert>
              <!-- Content Duplicate Alert (SHA-256 Match — Cannot be bypassed by Renumbering!) -->
              <v-alert
                v-if="auditSummary.content_dup_count > 0"
                type="error"
                variant="tonal"
                density="compact"
                class="mb-3 rounded-xl text-caption font-weight-bold"
                icon="mdi-content-copy"
              >
                <div class="d-flex align-center justify-space-between flex-wrap gap-2">
                  <span>
                    محتوى مكرّر ({{ auditSummary.content_dup_count }}): يوجد نموذج أسئلته وإجاباته مطابقة 100% لنموذج موجود مسبقاً (فحص بصمة SHA-256). إعادة الترقيم لا تحل تكرار المحتوى — يرجى إزالته من السلة.
                  </span>
                  <custom-btn
                    type="show"
                    :label="`إزالة النماذج المكررة ( ${auditSummary.content_dup_count} )`"
                    icon="mdi-delete-sweep-outline"
                    color="error"
                    variant="flat"
                    class="font-weight-bold"
                    :click="removeDuplicateContentModels"
                  />
                </div>
              </v-alert>

              <v-alert
                v-if="(auditSummary.db_collision_count > 0 || auditSummary.basket_dup_count > 0) && auditSummary.code_only_collision_count > 0"
                type="error"
                variant="tonal"
                density="compact"
                class="mb-3 rounded-xl text-caption font-weight-bold"
              >
                <div class="d-flex align-center justify-space-between flex-wrap gap-2">
                  <span>
                    <template v-if="auditSummary.db_collision_count > 0">
                      تعارض رموز ({{ auditSummary.db_collision_count }}): الرموز المعلّمة بالأحمر في الجدول موجودة مسبقاً في الاختبار المستهدف (بمحتوى مختلف).
                    </template>
                    <template v-else>
                      تعارض رموز داخل السلة: يوجد رموز نماذج مكررة — قم بتوحيدها لمنع التكرار.
                    </template>
                  </span>
                  <custom-btn
                    type="show"
                    :label="`إعادة الترقيم تلقائياً بدءاً من (# ${nextAppendSequence} )`"
                    icon="mdi-format-list-numbered"
                    color="error"
                    variant="flat"
                    class="font-weight-bold"
                    :click="autoRenumberStagedFromNextSequence"
                  />
                </div>
              </v-alert>
              <v-alert
                v-for="(gw, idx) in auditSummary.global_warnings"
                :key="'gw-' + idx"
                type="warning"
                variant="tonal"
                density="compact"
                class="mb-2 rounded-xl text-caption font-weight-bold"
              >
                {{ gw.message }}
              </v-alert>

              <!-- Unified Staging Queue Data Table (custom-data-table) -->
              <div class="rounded-2xl border-subtle overflow-x-auto mb-4 rm-staged-table">
                <custom-data-table
                  :headers="stagedTableHeaders"
                  :items="stagedTableItems"
                  :getData="getStagedTableData"
                  :customLoading="parsing"
                  class="bg-transparent"
                  :hasFilter="false"
                  :log="false"
                  :restore="false"
                  :showSelect="false"
                  :numbering="false"
                  :editItem="false"
                  :actionList="(item) => [
                    { title_ar: 'معاينة أسئلة النموذج', title_en: 'Preview Model', click: () => openModelPreview(item) },
                    { title_ar: 'تعديل رمز واسم النموذج', title_en: 'Edit Code & Name', click: () => openEditModelDialog(item) },
                    { title_ar: 'إزالة من السلة', title_en: 'Remove from Queue', click: () => removeStagedModelByUid(item._uid) },
                  ]"
                >
                  <template v-slot:item-slot="{ item, key }">
                    <template v-if="key === '_seq'">
                      <span class="font-mono font-weight-bold text-medium-emphasis">{{ item._seq }}</span>
                    </template>
                    <template v-else-if="key === 'version_code'">
                      <span
                        class="font-mono font-weight-black text-primary cursor-pointer"
                        @click="openModelPreview(item)"
                      >
                        {{ item.version_code }}
                      </span>
                    </template>

                    <template v-else-if="key === 'display_label'">
                      <div class="font-weight-bold text-body-2 cursor-pointer" @click="openModelPreview(item)">
                        {{ item.display_label || `نموذج ${item.version_code}` }}
                      </div>
                    </template>

                    <template v-else-if="key === 'source_info'">
                      <div class="text-caption">
                        <div class="font-weight-medium text-truncate" style="max-width: 220px;" v-if="item.source_file_name" :title="item.source_file_name">
                          {{ item.source_file_name }}
                        </div>
                        <div v-if="item.source_sheet_name && item.source_sheet_name !== item.display_label" class="text-medium-emphasis">
                          الشيت: {{ item.source_sheet_name }}
                        </div>
                      </div>
                    </template>

                    <template v-else-if="key === 'questions_count'">
                      <v-chip size="x-small" color="info" variant="tonal" class="font-weight-bold">
                        {{ item.questions_count }} سؤال
                      </v-chip>
                    </template>

                    <template v-else-if="key === 'total_marks'">
                      <span class="font-mono font-weight-bold text-body-2">{{ item.total_marks }}</span>
                    </template>

                    <template v-else-if="key === 'images_count'">
                      <span class="font-mono text-body-2">{{ item.images_count || 0 }}</span>
                    </template>

                    <template v-else-if="key === 'status'">
                      <v-chip
                        size="x-small"
                        :color="(item.duplicate_content_of || item.status === 'error' || isModelCodeColliding(item)) ? 'error' : (item.status === 'warning' ? 'warning' : 'success')"
                        variant="tonal"
                        class="font-weight-bold"
                      >
                        <v-icon start size="12">
                          {{ (item.duplicate_content_of || item.status === 'error' || isModelCodeColliding(item)) ? 'mdi-alert-circle' : (item.status === 'warning' ? 'mdi-alert' : 'mdi-check-circle') }}
                        </v-icon>
                        <template v-if="item.duplicate_content_of">
                          محتوى مكرّر ({{ item.duplicate_content_of }})
                        </template>
                        <template v-else-if="item.status === 'error'">
                          أخطاء ({{ item.errors.length }})
                        </template>
                        <template v-else-if="isModelCodeColliding(item)">
                          الرمز مكرر ({{ item.version_code }})
                        </template>
                        <template v-else-if="item.status === 'warning'">
                          تنبيه ({{ item.warnings.length }})
                        </template>
                        <template v-else>
                          سليم 100%
                        </template>
                      </v-chip>
                    </template>
                  </template>
                </custom-data-table>
              </div>
            </template>
          </div>

          <!-- Action Footer -->
          <div class="d-flex align-center justify-space-between flex-wrap gap-3 pt-4 border-t">
            <div class="d-flex align-center gap-2 flex-wrap">
              <custom-btn
                type="show"
                label="تفريغ السلة"
                icon="mdi-delete-sweep-outline"
                color="error"
                variant="text"
                v-if="stagedModels.length"
                class="font-weight-medium"
                :disabled="isImportBusy"
                :click="() => clearQueue(false)"
              />
              <custom-btn
                type="show"
                label="تصفير الكل"
                icon="mdi-restart"
                color="secondary"
                variant="outlined"
                class="font-weight-medium"
                :disabled="isImportBusy"
                :click="resetAll"
              />
              <span v-if="!stagedModels.length" class="text-caption text-medium-emphasis">
                بانتظار رفع ملف أو مجلد نماذج...
              </span>
            </div>

            <div class="d-flex align-center gap-3 ms-auto flex-wrap">
              <span v-if="commitDisabledHint" class="text-caption text-warning-darken-2 font-weight-medium">
                {{ commitDisabledHint }}
              </span>
              <custom-btn
                type="add"
                :label="activeImportJob?.is_active ? `جاري الحفظ (${activeImportJob.progress_percent || 0}%)` : (activeAppendExamId ? `إضافة (${stagedModels.length}) نماذج للاختبار` : `حفظ (${stagedModels.length}) نماذج جاهزة`)"
                icon="mdi-content-save-check-outline"
                color="primary"
                class="font-weight-bold px-6"
                :loading="committing || Boolean(activeImportJob?.is_active)"
                :disabled="!canCommit"
                :click="commitModels"
              />
            </div>
          </div>
        </v-card>
      </v-col>
    </v-row>

    <!-- Full Model Question-by-Question Preview Dialog -->
    <CustomDialog
      v-model="previewDialog"
      width="980"
      :title="previewModel ? `معاينة النموذج: ${previewModel.display_label || previewModel.version_code} (${previewModel.version_code})` : 'معاينة النموذج'"
      :subTitle="previewModel ? `${previewModel.questions_count} سؤالاً • ${previewModel.total_marks} درجة • المصدر: ${previewModel.source_file_name || ''}` : ''"
    >
      <div v-if="previewModel">
        <!-- Errors & Warnings for this model -->
        <v-alert
          v-for="(err, i) in previewModel.errors"
          :key="'pe-' + i"
          type="error"
          variant="tonal"
          density="compact"
          class="mb-2 rounded-lg text-caption font-weight-bold"
        >
          {{ err.message }}
        </v-alert>
        <v-alert
          v-for="(w, i) in previewModel.warnings"
          :key="'pw-' + i"
          type="warning"
          variant="tonal"
          density="compact"
          class="mb-2 rounded-lg text-caption font-weight-bold"
        >
          {{ w.message }}
        </v-alert>

        <!-- Hidden manual image upload input for attaching/replacing a question's image in preview -->
        <input
          ref="manualQuestionImageInput"
          type="file"
          accept=".png,.jpg,.jpeg,.gif,.webp,.bmp"
          class="d-none"
          @change="onManualQuestionImageSelected"
        />

        <!-- Unmatched Images Box (Zero Silent Drops: manual link / essay / ignore) -->
        <div
          v-if="previewModel.unmatched_images && previewModel.unmatched_images.length"
          class="pa-3 mb-3 rounded-xl border border-warning bg-amber-lighten-5"
        >
          <div class="d-flex align-center gap-2 mb-2 text-caption font-weight-black text-amber-darken-4">
            <v-icon size="18" color="warning">mdi-image-search-outline</v-icon>
            صور غير مربوطة تلقائياً في هذا المجلد ({{ previewModel.unmatched_images.length }}) — اختر الإجراء المناسب لكل صورة:
          </div>
          <div class="d-flex flex-column gap-2">
            <div
              v-for="(uImg, uIdx) in previewModel.unmatched_images"
              :key="uImg.file_name + '-' + uIdx"
              class="d-flex align-center justify-space-between flex-wrap gap-2 pa-2 rounded-lg bg-white border"
            >
              <div class="d-flex align-center gap-2">
                <img
                  :src="getMediaUrl(uImg.image)"
                  :alt="uImg.file_name"
                  class="rounded border bg-white"
                  style="width: 64px; height: 42px; object-fit: contain;"
                />
                <span class="text-caption font-weight-bold font-mono">{{ uImg.file_name }}</span>
              </div>
              <div class="d-flex align-center gap-2 flex-wrap">
                <v-select
                  v-model="uImg._targetQOrder"
                  :items="previewModel.questions.map(q => ({ title: `س ${q.order_index}`, value: q.order_index }))"
                  density="compact"
                  variant="outlined"
                  hide-details
                  placeholder="اختر السؤال"
                  style="width: 125px;"
                />
                <custom-btn
                  type="show"
                  label="ربط بالسؤال"
                  icon=""
                  color="primary"
                  variant="flat"
                  class="font-weight-bold"
                  :disabled="!uImg._targetQOrder"
                  :click="() => { linkUnmatchedToQuestion(uIdx) }"
                />
                <custom-btn
                  type="show"
                  label="إضافة كمقالي (4 درجات)"
                  icon="mdi-plus"
                  color="primary"
                  variant="tonal"
                  class="font-weight-bold"
                  :click="() => { addUnmatchedAsEssay(uIdx) }"
                />
                <custom-btn
                  type="show"
                  label="تجاهل"
                  icon=""
                  color="error"
                  variant="text"
                  :click="() => { ignoreUnmatchedImage(uIdx) }"
                />
              </div>
            </div>
          </div>
        </div>

        <div ref="previewQuestionsContainer" class="d-flex flex-column gap-3 mt-3 pe-1" style="max-height: 62vh; overflow-y: auto;">
          <template v-for="(q, qIdx) in previewModel.questions" :key="q.order_index + '-' + q.excel_row">
            <!-- ترويسة القسم تظهر مرة واحدة عند تغيّر نص الفقرة لمنع التكرار الممل -->
            <div
              v-if="q.section_header && (qIdx === 0 || q.section_header !== previewModel.questions[qIdx - 1].section_header)"
              class="q-section-banner px-3 py-2 rounded-lg text-caption font-weight-bold d-flex align-center gap-2"
            >
              <v-icon size="16" color="primary" class="flex-shrink-0">mdi-bookmark-outline</v-icon>
              <span>{{ q.section_header }}</span>
            </div>

            <div
              class="q-preview-card pa-4 rounded-xl border"
              :class="q.errors && q.errors.length ? 'border-error bg-red-lighten-5' : 'bg-surface'"
            >
              <!-- رأس البطاقة: مربع رقم السؤال + نص السؤال + مربعات النوع والدرجة -->
              <div class="d-flex align-start justify-space-between gap-3 mb-3">
                <div class="d-flex align-start gap-3 flex-grow-1">
                  <!-- مربع رقم السؤال (س 23) -->
                  <div class="q-num-box flex-shrink-0">
                    <span class="q-num-prefix">س</span>
                    <span class="q-num-val font-mono">{{ q.order_index }}</span>
                  </div>

                  <div class="flex-grow-1 pt-0.5">
                    <div v-if="q.content" class="text-body-2 font-weight-bold" style="white-space: pre-line; line-height: 1.75;">
                      {{ q.content }}
                    </div>
                    <div v-if="q.image" class="mt-2">
                      <img :src="getMediaUrl(q.image)" alt="صورة السؤال" class="bg-white pa-1" style="max-width: 100%; max-height: 220px; border-radius: 8px; border: 1px solid rgba(0,0,0,0.12);" />
                    </div>
                  </div>
                </div>

                <!-- مربعات النوع والدرجة + زر ربط/تغيير صورة يدوياً -->
                <div class="d-flex align-center gap-2 flex-shrink-0">
                  <custom-btn
                    type="show"
                    :label="q.image ? 'تغيير الصورة' : 'إرفاق صورة'"
                    :icon="q.image ? 'mdi-image-edit-outline' : 'mdi-image-plus-outline'"
                    color="primary"
                    variant="text"
                    class="font-weight-bold"
                    :loading="uploadingManualImageForOrder === q.order_index"
                    :title="q.image ? 'تغيير صورة السؤال' : 'إرفاق صورة لهذا السؤال'"
                    :click="() => { triggerManualQuestionImage(q) }"
                  />
                  <custom-btn
                    type="show"
                    :isIcon="true"
                    label="إزالة الصورة المرفقة"
                    icon="mdi-image-remove-outline"
                    color="error"
                    variant="text"
                    v-if="q.image && q.content"
                    title="إزالة الصورة المرفقة"
                    :click="() => { removeQuestionImage(q) }"
                  />
                  <div
                    class="q-meta-box"
                    :class="q.question_type === 'True/False' ? 'q-meta-tf' : (q.question_type === 'Essay' ? 'q-meta-essay' : 'q-meta-mcq')"
                  >
                    <v-icon size="14">
                      {{ q.question_type === 'True/False' ? 'mdi-check-decagram-outline' : (q.question_type === 'Essay' ? 'mdi-text-box-outline' : 'mdi-format-list-checks') }}
                    </v-icon>
                    <span>{{ q.question_type === 'True/False' ? 'صح وخطأ' : (q.question_type === 'Essay' ? 'مقالي' : 'خيارات') }}</span>
                  </div>

                  <div class="q-meta-box q-meta-mark">
                    <span v-if="Number(q.mark) === 1" class="font-weight-black">1 درجة</span>
                    <span v-else-if="Number(q.mark) === 2" class="font-weight-black">درجتان</span>
                    <span v-else class="font-weight-black">{{ q.mark }} درجات</span>
                  </div>
                </div>
              </div>

              <!-- الخيارات بمربعات أحرف واضحة -->
              <v-row v-if="q.options && q.options.length" dense class="mt-1">
                <v-col v-for="(opt, oIdx) in q.options" :key="oIdx" cols="12" sm="6">
                  <div
                    class="pa-2 px-3 rounded-lg border d-flex align-center gap-2 text-caption"
                    :class="opt.is_true ? 'border-success bg-green-lighten-5 font-weight-black' : 'bg-grey-lighten-5'"
                  >
                    <div
                      class="q-opt-letter flex-shrink-0"
                      :class="opt.is_true ? 'q-opt-letter-correct' : ''"
                    >
                      {{ q.question_type === 'True/False' ? (oIdx === 0 ? 'ص' : 'خ') : arabicLetters[oIdx] || (oIdx + 1) }}
                    </div>
                    <div class="flex-grow-1">
                      <span v-if="opt.text" style="white-space: pre-line;">{{ opt.text }}</span>
                      <div v-if="opt.image" class="mt-1">
                        <img :src="getMediaUrl(opt.image)" alt="صورة الخيار" style="max-width: 100%; max-height: 110px; border-radius: 6px;" />
                      </div>
                    </div>
                    <v-icon v-if="opt.is_true" size="16" color="success">mdi-check-circle</v-icon>
                  </div>
                </v-col>
              </v-row>
            </div>
          </template>
        </div>
      </div>

      <template #actions>
        <div class="d-flex align-center justify-space-between w-100 flex-wrap gap-2">
          <div class="d-flex align-center gap-2">
            <custom-btn
              type="show"
              label="النموذج السابق"
              icon="mdi-chevron-right"
              color="primary"
              variant="tonal"
              class="font-weight-bold"
              :disabled="previewModelIndex <= 0"
              :click="() => { stepPreviewModel(-1) }"
            />
            <span class="text-caption font-weight-bold font-mono text-medium-emphasis px-1">
              {{ previewModelIndex + 1 }} / {{ stagedModels.length }}
            </span>
            <custom-btn
              type="show"
              label="النموذج التالي"
              icon="mdi-chevron-left"
              color="primary"
              variant="tonal"
              class="font-weight-bold"
              :disabled="previewModelIndex >= stagedModels.length - 1"
              :click="() => { stepPreviewModel(1) }"
            />
          </div>

          <custom-btn type="cancel" label="إغلاق المعاينة" variant="text" :click="() => previewDialog = false" class="font-weight-bold" />
        </div>
      </template>
    </CustomDialog>

    <!-- Instructions & Image Linking Guide Dialog -->
    <CustomDialog
      v-model="guideDialog"
      width="780"
      title="دليل تجهيز ملفات النماذج وربط الصور"
      subTitle="المرجع المعتمد للموجهين وموظفي الكنترول لرفع النماذج الجاهزة بدقة 100%"
      :showClose="true"
    >
      <div class="d-flex flex-column gap-3 py-2 text-body-2" style="max-height: 68vh; overflow-y: auto;">
        <div class="pa-3 rounded-xl border bg-surface">
          <div class="font-weight-black text-primary mb-2">1. ربط صورة بسؤال مكتوب نصّه وخياراته في الإكسل (3 طرق مرنة):</div>
          <ul class="ps-5 mb-0 text-caption guide-list">
            <li>
              <strong>داخل ملف الإكسل (<code class="guide-code" dir="ltr">.xlsx</code>):</strong>
              إما إدراج الصورة مباشرة داخل خلية السؤال، أو إضافة عمود اختياري باسم
              <span class="guide-tag">صورة السؤال</span>
              وكتابة اسم ملف الصورة فيه (مثل: <code class="guide-code" dir="ltr">fig12.png</code>) ووضع الصورة داخل مجلد
              <span class="guide-tag">الصور</span>.
            </li>
            <li>
              <strong>عن طريق اسم ملف الصورة داخل مجلد <span class="guide-tag">الصور</span>:</strong>
              تسمية الملف برقم السؤال فقط (بدون إجابة ودرجة) مثل
              <code class="guide-code" dir="ltr">Q12.png</code> أو
              <code class="guide-code" dir="ltr"><bdi>شكل 12</bdi>.png</code> أو
              <code class="guide-code" dir="ltr"><bdi>صورة 12</bdi>.png</code>
              — فتُضاف الصورة فوق السؤال رقم 12 مع بقاء نصّه وخياراته كما هي.
            </li>
            <li>
              <strong>الربط اليدوي قبل الحفظ:</strong>
              من داخل نافذة «معاينة» يوجد زر <strong>«إرفاق / تغيير صورة»</strong> على كل سؤال، بالإضافة إلى صندوق <strong>«صور غير مربوطة»</strong> لربط أي صورة بالسؤال المناسب بضغطة زر.
            </li>
          </ul>
        </div>

        <div class="pa-3 rounded-xl border bg-surface">
          <div class="font-weight-black text-primary mb-2">2. التمييز التلقائي بين سؤال مصوّر كامل وصورة مرفقة:</div>
          <ul class="ps-5 mb-0 text-caption guide-list">
            <li>
              <code class="guide-code" dir="ltr">Q24-2-2-.png</code> أو
              <code class="guide-code" dir="ltr">Q35-3-3-.PNG</code>
              <strong>(رقم السؤال – الإجابة الصحيحة – الدرجة)</strong> =
              <strong>سؤال مصوّر كامل</strong> (مثل الرياضيات والعلوم والفيزياء والكيمياء والأحياء)؛ يُدرج في موضعه الدقيق وتُحفظ إجابته ودرجته في مفتاح <code class="guide-code" dir="ltr">OMR</code> تلقائياً.
            </li>
            <li>
              <code class="guide-code" dir="ltr">Q12.png</code> أو
              <code class="guide-code" dir="ltr"><bdi>شكل 12</bdi>.png</code>
              <strong>(رقم السؤال فقط)</strong> =
              <strong>صورة مرفقة</strong> تُعرض فوق السؤال رقم 12 المكتوب في الإكسل.
            </li>
          </ul>
        </div>

        <div class="pa-3 rounded-xl border bg-surface">
          <div class="font-weight-black text-primary mb-2">3. حزم الوزارة المعتمدة (الصف التاسع والصف الثالث الثانوي):</div>
          <ul class="ps-5 mb-0 text-caption guide-list">
            <li>
              <strong>النماذج المصوّرة بالكامل بدون ملف إكسل</strong> (مثل التفاضل والتكامل والجبر والهندسة):
              مجلد لكل نموذج بداخله مجلدا
              <code class="guide-code" dir="ltr">T AND F</code> (أو <code class="guide-code" dir="ltr">T&amp;F</code>) و
              <code class="guide-code" dir="ltr">MCQ</code>.
            </li>
            <li>
              <strong>الخرائط والأشكال المشتركة</strong> (مثل <code class="guide-code" dir="ltr"><bdi>الخريطة 8</bdi>.PNG</code> في الاجتماعيات):
              تُربط تلقائياً بأول سؤال يذكر الخريطة مع ترويسة <em>«تأمل الخريطة التالية ثم أجب عن السؤالين (49 – 50)»</em> دون تكرار الصورة.
            </li>
            <li>
              <strong>أسئلة الحفظ والمقالي</strong> (مثل <code class="guide-code" dir="ltr"><bdi>الحفظ 22</bdi>.PNG</code> أو أسماء تحوي: <span class="guide-tag">حفظ</span>، <span class="guide-tag">تلاوة</span>، <span class="guide-tag">تعبير</span>، <span class="guide-tag">إنشاء</span>، <span class="guide-tag">مقالي</span>):
              تُضاف تلقائياً في نهاية النموذج بدرجتها المكمّلة.
            </li>
            <li>
              <strong>الثوابت العامة</strong> (مثل <code class="guide-code" dir="ltr"><bdi>الثوابت سطرين</bdi>.png</code> في جذر مجلد الفيزياء):
              تُفصل تلقائياً كمرجع عام ولا تختلط بالأسئلة.
            </li>
            <li>
              <strong>أي صورة باسم غير معروف:</strong>
              لا تُحذف ولا تُضاف عشوائياً؛ بل تظهر في صندوق <strong>«صور غير مربوطة»</strong> داخل المعاينة ليختار الموظف ربطها بأي سؤال أو إضافتها كمقالي أو تجاهلها.
            </li>
          </ul>
        </div>
      </div>

      <template #actions>
        <custom-btn type="cancel" label="إغلاق الدليل" variant="tonal" color="primary" :click="() => guideDialog = false" class="ms-auto font-weight-bold" />
      </template>
    </CustomDialog>

    <!-- Edit Model Code / Label Dialog -->
    <CustomDialog
      v-model="editModelDialog"
      width="460"
      height="auto"
      title="تعديل بيانات النموذج في السلة"
      subTitle="تحديث رمز النموذج أو اسمه المعروض قبل الحفظ النهائي"
    >
      <v-row dense class="pt-2">
        <v-col cols="12">
          <v-text-field
            v-model="editModelForm.version_code"
            label="رمز النموذج (مثال: M01)" :maxlength="50" :counter="50" :rules="[$max_length(50)]"
            variant="outlined"
            density="compact"
            rounded="lg"
          />
        </v-col>
        <v-col cols="12">
          <v-text-field
            v-model="editModelForm.display_label"
            label="الاسم المعروض (مثال: نموذج 01)" :maxlength="120" :counter="120" :rules="[$max_length(120)]"
            variant="outlined"
            density="compact"
            rounded="lg"
          />
        </v-col>
      </v-row>
      <template #actions>
        <custom-btn type="cancel" label="إلغاء" variant="text" :click="() => editModelDialog = false" />
        <custom-btn type="add" label="حفظ التعديل" color="primary" :click="saveEditedModel" />
      </template>
    </CustomDialog>

    <!-- Duplicate Draft Exam Confirmation Dialog -->
    <CustomDialog
      v-model="duplicateConfirmDialog"
      title="تأكيد قبل إنشاء اختبار مكرر لنفس المادة"
      width="560"
      height="auto"
    >
      <v-alert type="warning" variant="tonal" density="comfortable" class="mb-3 rounded-xl text-body-2">
        يوجد مسبقاً <strong>({{ existingDraftMatches.length }})</strong> اختبار نماذج جاهزة مسوّدة لنفس المادة
        <span v-if="selectedSubjectName"><strong>({{ selectedSubjectName }})</strong></span>!
        <div class="text-caption mt-1">
          يُنصح بـ <strong>إلحاق النماذج بالاختبار السابق</strong> لمنع تشتّت وتكرار الاختبارات في الأرشيف.
        </div>
      </v-alert>
      <div
        v-for="ex in existingDraftMatches"
        :key="'confirm-dup-' + ex.id"
        class="pa-3 mb-2 rounded-lg border-subtle d-flex align-center justify-space-between gap-2"
      >
        <div>
          <div class="font-weight-bold text-body-2">{{ ex.title }}</div>
          <div class="text-caption text-medium-emphasis">
            {{ ex.models_count }} نموذج ({{ ex.version_codes.slice(0, 4).join('، ') }}{{ ex.version_codes.length > 4 ? '...' : '' }}) • الدرجة: {{ ex.total_marks }}
          </div>
        </div>
        <custom-btn
          type="show"
          label="إلحاق هنا"
          icon="mdi-playlist-plus"
          color="primary"
          variant="flat"
          class="font-weight-bold"
          :click="() => { duplicateConfirmDialog = false; switchToAppendExam(ex) }"
        />
      </div>
      <template #actions>
        <custom-btn type="cancel" label="تراجع" variant="text" :click="() => duplicateConfirmDialog = false" />
        <custom-btn
          type="show"
          label="المتابعة وإنشاء اختبار جديد منفصل"
          icon="mdi-plus"
          color="warning"
          variant="tonal"
          class="font-weight-bold"
          :click="confirmCreateDuplicateExam"
        />
      </template>
    </CustomDialog>

    <!-- Feedback Snackbar -->
    <v-snackbar v-model="snackbar.show" :color="snackbar.color" timeout="5000" location="bottom">
      {{ snackbar.text }}
    </v-snackbar>
  </div>
</template>

<script>
import { examsService } from '@/services/examsService'
import { readyModelsImportJobService } from '@/services/readyModelsImportJobService'
import { cleanRelativePath, readDroppedEntries, triggerWebkitDirectoryInput } from '@/utils/directoryPicker'
import settings from '../../../../settings'
import ReadyModelsImportJobBanner from './ReadyModelsImportJobBanner.vue'

export default {
  name: 'ReadyModelsImportPanel',
  components: { ReadyModelsImportJobBanner },
  props: {
    appendExamId: {
      type: [String, Number],
      default: null,
    },
    appendExamTitle: {
      type: String,
      default: '',
    },
  },

  data() {
    return {
      uploadTab: 'archive',
      importMode: 'ministry_package',
      codePrefix: 'M',
      isDragOver: false,
      parsing: false,
      committing: false,
      activeImportJob: null,
      downloadingTemplate: null,

      meta: {
        institution_type: 'school',
        year: null,
        stage: null,
        class_track: null,
        subject: null,
        college: null,
        department: null,
        specialization: null,
        semester_subject: null,
        institute_field: null,
        institute_edu_system: null,
        institute_spec: null,
        institute_curriculum: null,
        institute_subject: null,
        title: '',
        total_marks: null,
      },

      stagedModels: [],
      stagedAuxiliaryAssets: [],
      lastSavedExam: null,
      localAppendExamId: null,
      appendExamDetails: null,
      existingDraftMatches: [],
      existingApprovedMatches: [],
      selectedSubjectName: '',
      autoFilledTitle: false,
      autoFilledTotalMarks: false,
      duplicateConfirmDialog: false,
      availableSheets: [],
      sheetsSelectionDirty: false,
      lastMultiSheetFile: null,
      autoDetectedNotices: [],
      rejectedFiles: [],
      uidCounter: 1,

      // Unified custom-data-table state for staged queue
      stagedSearch: '',
      stagedPage: 1,
      stagedPerPage: 10,
      stagedTableHeaders: [
        { title: '#', key: '_seq', width: '56px', align: 'center', sortable: false },
        { title: 'الرمز', key: 'version_code', sortable: false },
        { title: 'النموذج', key: 'display_label', sortable: false },
        { title: 'الملف المصدر', key: 'source_info', sortable: false },
        { title: 'الأسئلة', key: 'questions_count', align: 'center', sortable: false },
        { title: 'الدرجة', key: 'total_marks', align: 'center', sortable: false },
        { title: 'الصور', key: 'images_count', align: 'center', sortable: false },
        { title: 'نتيجة الفحص', key: 'status', align: 'center', sortable: false },
      ],

      // Edit Model Code / Label dialog
      editModelDialog: false,
      editModelTargetUid: null,
      editModelForm: { version_code: '', display_label: '' },

      previewDialog: false,
      previewModelIndex: 0,
      guideDialog: false,
      manualImageTargetQ: null,
      uploadingManualImageForOrder: null,
      arabicLetters: ['أ', 'ب', 'ج', 'د', 'هـ'],

      snackbar: {
        show: false,
        text: '',
        color: 'success',
      },
    }
  },

  computed: {
    activeAppendExamId() {
      return this.localAppendExamId || this.appendExamId || null
    },

    existingDbVersions() {
      return Array.isArray(this.appendExamDetails?.versions) ? this.appendExamDetails.versions : []
    },

    nextAppendSequence() {
      const maxDb = this.existingDbVersions.reduce((mx, v) => Math.max(mx, Number(v.sequence_order || 0)), 0)
      return maxDb + 1
    },

    schoolSubjectParam() {
      if (this.meta.class_track) return { class_track: this.meta.class_track }
      if (this.meta.stage) return { stage: this.meta.stage }
      return null
    },

    instituteSpecParam() {
      const p = {}
      if (this.meta.institute_field) p.field = this.meta.institute_field
      if (this.meta.institute_edu_system) p.education_system = this.meta.institute_edu_system
      return Object.keys(p).length ? p : null
    },

    computedMarksFromFiles() {
      if (!this.stagedModels.length) return null
      const counts = {}
      for (const m of this.stagedModels) {
        if (m.questions_count > 0) {
          const mk = Number(m.total_marks) || 0
          counts[mk] = (counts[mk] || 0) + 1
        }
      }
      let bestMark = null
      let bestFreq = 0
      for (const [k, v] of Object.entries(counts)) {
        if (v > bestFreq) {
          bestFreq = v
          bestMark = Number(k)
        }
      }
      return bestMark
    },

    computedMarksSummaryText() {
      const validMarks = this.stagedModels
        .filter(m => m.questions_count > 0)
        .map(m => Number(m.total_marks) || 0)
      if (!validMarks.length) return ''
      const min = Math.min(...validMarks)
      const max = Math.max(...validMarks)
      if (min === max) return `${min} درجة`
      return `${min} – ${max} درجة (الأكثر تكراراً: ${this.computedMarksFromFiles})`
    },

    commitDisabledHint() {
      if (this.parsing || this.committing || this.stagedModels.length === 0) return ''
      if (this.activeAppendExamId) {
        if (this.appendExamDetails?.is_approved) return 'الاختبار معتمد ومجمّد حالياً ولا يقبل إلحاق نماذج.'
        if (this.auditSummary.total_errors > 0) return 'يرجى معالجة الأخطاء الظاهرة في الجدول أولاً.'
        return ''
      }
      if (this.hasApprovedExamBlock) return 'لا يمكن حفظ اختبار جديد لوجود اختبار معتمد ومجمّد مسبقاً لهذه المادة.'
      if (!this.meta.year && !this.hasRequiredSubject) return 'يرجى تحديد العام الدراسي والمادة الدراسية للحفظ.'
      if (!this.meta.year) return 'يرجى تحديد العام الدراسي للحفظ.'
      if (!this.hasRequiredSubject) return 'يرجى تحديد المادة الدراسية للحفظ.'
      if (this.auditSummary.total_errors > 0) return 'يرجى معالجة الأخطاء الظاهرة في الجدول أولاً.'
      return ''
    },

    auditSummary() {
      const models = this.stagedModels
      const globalWarnings = []
      const codeFreq = {}
      const existingDbCodes = new Set(
        this.existingDbVersions.map(v => String(v.versionCode || '').trim().toUpperCase())
      )
      let existingDbCollisionErrors = 0
      let contentDupCount = 0
      let codeOnlyCollisionCount = 0
      const collidedCodes = []
      const seenFingerprints = new Map()
      for (const m of models) {
        const c = String(m.version_code || '').trim().toUpperCase()
        const isContentDup = Boolean(
          m.duplicate_content_of
          || (m.errors || []).some(e => e.code === 'ERR_DUPLICATE_MODEL_CONTENT' || e.code === 'ERR_DUPLICATE_BASKET_CONTENT')
        )
        let localFpDup = false
        if (!isContentDup && m.content_fingerprint) {
          if (seenFingerprints.has(m.content_fingerprint)) {
            localFpDup = true
          } else {
            seenFingerprints.set(m.content_fingerprint, m.version_code)
          }
        }
        if (isContentDup || localFpDup) {
          contentDupCount += 1
        }
        if (c) {
          codeFreq[c] = (codeFreq[c] || 0) + 1
          if (existingDbCodes.has(c)) {
            existingDbCollisionErrors += 1
            collidedCodes.push(c)
            if (!isContentDup && !localFpDup) {
              codeOnlyCollisionCount += 1
            }
          }
        }
      }
      const collidedCodesSet = new Set(collidedCodes)
      let duplicateCodeErrors = 0
      for (const [c, freq] of Object.entries(codeFreq)) {
        if (freq > 1) {
          duplicateCodeErrors += 1
          collidedCodesSet.add(c)
          codeOnlyCollisionCount += 1
        }
      }

      // Check cross-model question count consistency
      const qCounts = models.filter(m => m.questions_count > 0).map(m => m.questions_count)
      if (qCounts.length > 1) {
        const freq = {}
        qCounts.forEach(c => { freq[c] = (freq[c] || 0) + 1 })
        const majority = Number(Object.entries(freq).sort((a, b) => b[1] - a[1])[0][0])
        const diff = models.filter(m => m.questions_count > 0 && m.questions_count !== majority)
        if (diff.length > 0) {
          globalWarnings.push({
            message: `تنبيه: اختلاف عدد الأسئلة بين النماذج (الأغلبية ${majority} سؤالاً، وتختلف النماذج: ${diff.map(d => `${d.version_code} [${d.questions_count}]`).join('، ')}).`,
          })
        }
      }

      // Check cross-model marks consistency
      const targetMarks = this.meta.total_marks ? Number(this.meta.total_marks) : this.computedMarksFromFiles
      if (targetMarks != null && models.length > 0) {
        const diffMarks = models.filter(m => m.questions_count > 0 && Math.abs((Number(m.total_marks) || 0) - targetMarks) > 0.01)
        if (diffMarks.length > 0) {
          globalWarnings.push({
            message: `تنبيه: اختلاف مجموع الدرجات عن الدرجة المعتمدة (${targetMarks}) في النماذج: ${diffMarks.map(d => `${d.version_code} [${d.total_marks}]`).join('، ')}.`,
          })
        }
      }

      const questionErrorsCount = models.reduce((s, m) => s + (m.errors?.length || 0), 0)
      const totalErrors = duplicateCodeErrors + existingDbCollisionErrors + questionErrorsCount
      const totalWarnings = globalWarnings.length + models.reduce((s, m) => s + (m.warnings?.length || 0), 0)
      const totalQuestions = models.reduce((s, m) => s + (m.questions_count || 0), 0)
      const totalImages = models.reduce((s, m) => s + (m.images_count || 0), 0)

      return {
        models_count: models.length,
        total_questions: totalQuestions,
        total_images: totalImages,
        total_errors: totalErrors,
        question_errors_count: questionErrorsCount,
        content_dup_count: contentDupCount,
        code_only_collision_count: codeOnlyCollisionCount,
        db_collision_count: existingDbCollisionErrors,
        basket_dup_count: duplicateCodeErrors,
        collided_codes_set: collidedCodesSet,
        total_warnings: totalWarnings,
        global_warnings: globalWarnings,
      }
    },

    subjectMismatchWarning() {
      if (!this.stagedModels.length) return null
      const targetSubj = String(
        this.activeAppendExamId
          ? (this.appendExamDetails?.subjectName || this.appendExamDetails?.subject_name || this.appendExamDetails?.title || '')
          : (this.selectedSubjectName || this.meta.title || '')
      ).trim()
      if (!targetSubj) return null

      const rules = [
        { key: 'islamic', label: 'التربية الإسلامية', rx: /(التربي[ةه]\s*ال[إا]سلامي|اسلامي[ةه]|إسلامي[ةه]|islamic)/i },
        { key: 'quran', label: 'القرآن الكريم', rx: /(قر[آا]ن|quran)/i },
        { key: 'science', label: 'العلوم', rx: /(العلوم|علوم|science)/i },
        { key: 'chemistry', label: 'الكيمياء', rx: /(كيمياء|chemistry|chem)/i },
        { key: 'physics', label: 'الفيزياء', rx: /(فيزياء|physics|phys)/i },
        { key: 'biology', label: 'الأحياء', rx: /([أا]حياء|biology|bio)/i },
        { key: 'math', label: 'الرياضيات / التفاضل / الجبر', rx: /(رياضيات|تفاضل|تكامل|جبر|هندس[ةه]|math|calc)/i },
        { key: 'english', label: 'اللغة الإنجليزية', rx: /(انجليز|إنجليز|english|\beng\b)/i },
        { key: 'arabic', label: 'اللغة العربية', rx: /(اللغ[ةه]\s*العربي|عربي[ةه]|نحو|قراء[ةه]|arabic)/i },
        { key: 'history', label: 'التاريخ', rx: /(تاريخ|history)/i },
        { key: 'geography', label: 'الجغرافيا', rx: /(جغرافيا|geography)/i },
      ]

      const targetMatch = rules.find(r => r.rx.test(targetSubj))
      if (!targetMatch) return null

      const sampleText = this.stagedModels
        .slice(0, 5)
        .map(m => `${m.source_file_name || ''} ${m.source_sheet_name || ''}`)
        .join(' ')
      const fileMatch = rules.find(r => r.rx.test(sampleText))
      if (!fileMatch || fileMatch.key === targetMatch.key) return null

      return {
        detectedLabel: fileMatch.label,
        targetLabel: targetSubj,
        message: `تنبيه تعارض مادة: الملفات المرفوعة تبدو أنها تخص (${fileMatch.label}) بينما المادة المختارة حالياً هي (${targetSubj}) — تأكد من اختيار المادة الصحيحة حتى لا تُحفظ النماذج تحت مادة خاطئة!`,
      }
    },

    hasRequiredSubject() {
      if (this.activeAppendExamId) return !this.appendExamDetails?.is_approved
      if (this.meta.institution_type === 'university') return !!this.meta.semester_subject
      if (this.meta.institution_type === 'institute') return !!this.meta.institute_subject
      return !!this.meta.subject
    },

    hasApprovedExamBlock() {
      return !this.activeAppendExamId && this.existingApprovedMatches.length > 0
    },

    isImportBusy() {
      return Boolean(this.parsing || this.committing || this.activeImportJob?.is_active)
    },

    canCommit() {
      return (
        !this.isImportBusy &&
        !this.hasApprovedExamBlock &&
        this.stagedModels.length > 0 &&
        this.auditSummary.total_errors === 0 &&
        (this.activeAppendExamId ? true : Boolean(this.meta.year)) &&
        this.hasRequiredSubject
      )
    },

    isCodePrefixLocked() {
      return Boolean(this.activeAppendExamId && this.existingDbVersions.length > 0)
    },

    previewModel() {
      if (!this.stagedModels.length) return null
      return this.stagedModels[this.previewModelIndex] || this.stagedModels[0]
    },

    filteredStagedModels() {
      const list = this.stagedModels.map((m, idx) => ({ ...m, _seq: idx + 1 }))
      const q = (this.stagedSearch || '').trim().toLowerCase()
      if (!q) return list
      return list.filter(m => {
        const hay = [m.version_code, m.display_label, m.source_file_name, m.source_sheet_name]
          .filter(Boolean).join(' ').toLowerCase()
        return hay.includes(q)
      })
    },

    stagedTableItems() {
      const all = this.filteredStagedModels
      const perPage = Math.max(1, Number(this.stagedPerPage) || 10)
      const numPages = Math.max(1, Math.ceil(all.length / perPage))
      const currentPage = Math.min(Math.max(1, Number(this.stagedPage) || 1), numPages)
      const start = (currentPage - 1) * perPage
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
      }
    },
  },

  watch: {
    activeAppendExamId: {
      immediate: true,
      handler(newId) {
        if (newId) {
          this.loadAppendExamDetails(newId)
        } else {
          this.appendExamDetails = null
        }
      },
    },
    'meta.year'() {
      this.checkDuplicateDraftExams()
    },
    'meta.subject'() {
      this.checkDuplicateDraftExams()
    },
    'meta.semester_subject'() {
      this.checkDuplicateDraftExams()
    },
    'meta.institute_subject'() {
      this.checkDuplicateDraftExams()
    },
    'meta.class_track'() {
      this.checkDuplicateDraftExams()
    },
  },

  activated() {
    if (this.activeAppendExamId) {
      this.loadAppendExamDetails(this.activeAppendExamId)
    }
    this.resumeActiveImportJob()
  },

  beforeUnmount() {
    this.stopImportJobPolling()
  },

  methods: {
    async loadAppendExamDetails(examId) {
      if (!examId) return
      try {
        const details = await examsService.getExamModelsDetails(examId, { include_questions: false })
        if (details && details.id) {
          this.appendExamDetails = details
          if (details.total_marks) {
            this.meta.total_marks = Number(details.total_marks)
          }
          // Auto-match existing prefix style (PAT01 vs M01) so newly appended models stay visually uniform!
          const firstCode = String(details.versions?.[0]?.versionCode || '')
          if (/^PAT\d+/i.test(firstCode)) {
            this.codePrefix = 'PAT'
            if (this.stagedModels.length > 0) this.applyCodePrefixToAllStaged()
          } else if (/^M\d+/i.test(firstCode)) {
            this.codePrefix = 'M'
            if (this.stagedModels.length > 0) this.applyCodePrefixToAllStaged()
          }
        }
      } catch (e) {
        console.warn('Could not load target append exam details:', e)
      }
    },

    async checkDuplicateDraftExams() {
      if (this.activeAppendExamId) {
        this.existingDraftMatches = []
        this.existingApprovedMatches = []
        return
      }
      const subjectId =
        this.meta.institution_type === 'university'
          ? this.meta.semester_subject
          : (this.meta.institution_type === 'institute' ? this.meta.institute_subject : this.meta.subject)
      if (!this.meta.year || !subjectId) {
        this.existingDraftMatches = []
        this.existingApprovedMatches = []
        return
      }
      try {
        const res = await examsService.checkExistingReadyExams({
          institution_type: this.meta.institution_type,
          year: this.meta.year,
          class_track: this.meta.class_track || undefined,
          subject: this.meta.institution_type === 'school' ? this.meta.subject : undefined,
          semester_subject: this.meta.institution_type === 'university' ? this.meta.semester_subject : undefined,
          institute_subject: this.meta.institution_type === 'institute' ? this.meta.institute_subject : undefined,
        })
        const matches = res?.matches || []
        this.existingDraftMatches = matches.filter(m => !m.is_approved)
        this.existingApprovedMatches = matches.filter(m => m.is_approved)
        this.selectedSubjectName = res?.selected_subject_name || ''
      } catch {
        this.existingDraftMatches = []
        this.existingApprovedMatches = []
        this.selectedSubjectName = ''
      }
    },

    isModelCodeColliding(model) {
      const code = String(model?.version_code || '').trim().toUpperCase()
      if (!code) return false
      return Boolean(this.auditSummary?.collided_codes_set?.has(code))
    },

    removeDuplicateContentModels() {
      const before = this.stagedModels.length
      const seenFps = new Set()
      this.stagedModels = this.stagedModels.filter((m) => {
        const hasDupErr = Boolean(
          m.duplicate_content_of
          || (m.errors || []).some(e => e.code === 'ERR_DUPLICATE_MODEL_CONTENT' || e.code === 'ERR_DUPLICATE_BASKET_CONTENT')
        )
        if (hasDupErr) return false
        if (m.content_fingerprint) {
          if (seenFps.has(m.content_fingerprint)) return false
          seenFps.add(m.content_fingerprint)
        }
        return true
      })
      const removed = before - this.stagedModels.length
      if (removed > 0) {
        this.notify(`تمت إزالة (${removed}) نموذجاً مكرّر المحتوى من السلة.`, 'info')
      }
    },

    autoRenumberStagedFromNextSequence() {
      const prefix = this.codePrefix || 'M'
      const existingDbCodes = new Set(
        this.existingDbVersions.map(v => String(v.versionCode || '').trim().toUpperCase())
      )
      let seq = Math.max(1, Number(this.nextAppendSequence || 1))
      const used = new Set(existingDbCodes)
      this.stagedModels = this.stagedModels.map((m) => {
        let code = ''
        while (true) {
          const numStr = String(seq).padStart(2, '0')
          code = `${prefix}${numStr}`
          if (!used.has(code.toUpperCase())) {
            used.add(code.toUpperCase())
            break
          }
          seq += 1
        }
        const label = `نموذج ${String(seq).padStart(2, '0')}`
        seq += 1
        // Only clear code-collision errors; NEVER clear SHA-256 content-duplicate errors!
        const remainingErrors = (m.errors || []).filter(e => e.code !== 'ERR_DUPLICATE_MODEL_CODE')
        const nextStatus = remainingErrors.length ? 'error' : ((m.warnings || []).length ? 'warning' : 'valid')
        return {
          ...m,
          version_code: code,
          display_label: label,
          errors: remainingErrors,
          status: nextStatus,
        }
      })
      this.notify(`تمت إعادة ترقيم (${this.stagedModels.length}) نموذجاً تلقائياً.`, 'success')
    },

    switchToAppendExam(existingExam) {
      this.localAppendExamId = existingExam.id
      this.existingDraftMatches = []
      this.notify(`تم التبديل لوضع الإلحاق على الاختبار "${existingExam.title}" بنفس إعداداته.`, 'info')
    },

    exitLocalAppendMode() {
      this.localAppendExamId = null
      this.appendExamDetails = null
      this.checkDuplicateDraftExams()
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
    notify(text, color = 'success') {
      this.snackbar = { show: true, text, color }
    },

    onInstitutionChange() {
      this.meta.stage = null
      this.meta.class_track = null
      this.meta.subject = null
      this.meta.college = null
      this.meta.department = null
      this.meta.specialization = null
      this.meta.semester_subject = null
      this.meta.institute_field = null
      this.meta.institute_edu_system = null
      this.meta.institute_spec = null
      this.meta.institute_curriculum = null
      this.meta.institute_subject = null
    },

    onStageChange() {
      this.meta.class_track = null
      this.meta.subject = null
    },

    async downloadTemplate(mode) {
      this.downloadingTemplate = mode
      try {
        const resp = await examsService.downloadReadyModelsTemplate(mode)
        const blob = new Blob([resp.data], { type: 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet' })
        const url = window.URL.createObjectURL(blob)
        const a = document.createElement('a')
        a.href = url
        a.download = mode === 'multi_sheet' ? 'ready_exam_models_multi_sheet_template.xlsx' : 'ready_exam_model_single_template.xlsx'
        document.body.appendChild(a)
        a.click()
        document.body.removeChild(a)
        window.URL.revokeObjectURL(url)
      } catch (err) {
        this.notify('تعذر تحميل القالب، حاول مرة أخرى.', 'error')
      } finally {
        this.downloadingTemplate = null
      }
    },

    onDropzoneClick() {
      if (this.isImportBusy) return
      if (this.hasApprovedExamBlock) {
        this.notify('لا يمكن استيراد اختبار جديد لوجود اختبار معتمد مسبقاً لهذه المادة.', 'error')
        return
      }
      if (this.uploadTab === 'folder') {
        this.triggerFolderPicker()
      } else {
        this.triggerExcelPicker()
      }
    },

    triggerFolderPicker() {
      if (this.isImportBusy || this.hasApprovedExamBlock) return
      // Use native <input type="file" webkitdirectory> directly: Chromium's
      // window.showDirectoryPicker() silently hides Windows folders whose names
      // begin with invisible BiDi marks (\u200f), such as Arabic-locale PAT folders.
      triggerWebkitDirectoryInput(this.$refs.folderInput)
    },

    triggerExcelPicker() {
      if (this.isImportBusy || this.hasApprovedExamBlock) return
      if (this.$refs.excelInput) {
        this.$refs.excelInput.value = ''
        this.$refs.excelInput.click()
      }
    },

    onFilesSelected(e) {
      const files = Array.from(e.target.files || [])
      e.target.value = ''
      if (files.length) this.processFiles(files)
    },

    onFolderSelected(e) {
      const allFiles = Array.from(e.target.files || [])
      e.target.value = ''
      if (!allFiles.length) return

      // Filter client-side to only Excel + image + archive files (ignore ~$ lock files, .docx, OS junk)
      const allowedExt = /\.(xls|xlsx|xlsm|png|jpg|jpeg|gif|bmp|webp|zip|rar|7z|tar|gz|tgz|bz2|xz)$/i
      const filtered = allFiles.filter(f => {
        const name = f.name || ''
        if (name.startsWith('~$') || name.startsWith('.')) return false
        return allowedExt.test(name)
      })
      if (!filtered.length) {
        this.notify('لم يتم العثور على ملفات Excel أو صور داخل المجلد المختار.', 'warning')
        return
      }
      if (filtered.length > 2000) {
        this.notify(`المجلد يحتوي على (${filtered.length}) ملفاً وهو يتجاوز الحد الأقصى للدفعة الواحدة (2000). يرجى تقسيم المجلد أو ضغطه في ملف ZIP.`, 'warning')
        return
      }
      const relPaths = filtered.map(f => cleanRelativePath(f.webkitRelativePath || f.name))
      const foldersSeen = new Set()
      relPaths.forEach(rp => {
        const parts = rp.split('/').filter(Boolean)
        if (parts.length >= 2) foldersSeen.add(parts.slice(0, 2).join('/'))
      })
      const skippedCount = allFiles.length - filtered.length
      if (skippedCount > 0) {
        this.notify(`تم تجاهل (${skippedCount}) ملفاً غير مدعوم أو مؤقت داخل المجلد؛ سيتم فحص (${filtered.length}) ملفاً من (${foldersSeen.size || 1}) مجلد.`, 'info')
      }
      this.importMode = 'ministry_package'
      this.processFiles(filtered, null, true, relPaths)
    },

    async onFilesDropped(e) {
      this.isDragOver = false
      let skippedDirs = []
      const droppedEntries = await readDroppedEntries(e.dataTransfer, (list) => { skippedDirs = list })
      if (droppedEntries) {
        if (skippedDirs.length) {
          this.notify(`تخطّى المتصفح (${skippedDirs.length}) مجلداً/ملفاً بسبب علامات اتجاه خفية (\\u200f) أو صلاحيات القراءة. يُنصح بضغط المجلد كملف ZIP.`, 'warning')
        }
        const allowedExt = /\.(xls|xlsx|xlsm|png|jpg|jpeg|gif|bmp|webp|zip|rar|7z|tar|gz|tgz|bz2|xz)$/i
        const filtered = droppedEntries.filter(({ file }) => {
          const name = file.name || ''
          return !name.startsWith('~$') && !name.startsWith('.') && allowedExt.test(name)
        })
        if (!filtered.length) {
          this.notify('لم يتم العثور على ملفات Excel أو صور داخل المجلد المسحوب. إذا كان المجلد يحتوي على علامات اتجاه خفية، استخدم زر «اختيار مجلد المادة (PATs)».', 'warning')
          return
        }
        this.uploadTab = 'folder'
        this.importMode = 'ministry_package'
        await this.processFiles(filtered.map(i => i.file), null, true, filtered.map(i => i.relativePath))
        return
      }
      const files = Array.from(e.dataTransfer?.files || [])
      if (files.length) this.processFiles(files)
    },

    async processFiles(files, selectedSheetsOverride = null, isFolderUpload = false, customRelPaths = null) {
      if (this.hasApprovedExamBlock) {
        this.notify('لا يمكن استيراد اختبار جديد لوجود اختبار معتمد مسبقاً لهذه المادة.', 'error')
        return
      }
      this.parsing = true
      try {
        const fd = new FormData()
        const relPaths = []
        files.forEach((f, idx) => {
          fd.append('files', f)
          const rp = Array.isArray(customRelPaths) ? customRelPaths[idx] : f.webkitRelativePath
          if (isFolderUpload || rp) {
            relPaths.push(rp || f.name)
          }
        })
        if (relPaths.length === files.length && relPaths.length > 0) {
          fd.append('relative_paths', JSON.stringify(relPaths))
        }
        fd.append('import_mode', isFolderUpload ? 'ministry_package' : this.importMode)
        if (this.meta.total_marks) fd.append('expected_total_marks', String(this.meta.total_marks))
        if (this.activeAppendExamId) fd.append('exam_id', String(this.activeAppendExamId))

        if (
          !selectedSheetsOverride
          && (this.stagedModels.length > 0 || this.activeAppendExamId)
        ) {
          const baseSeq = this.activeAppendExamId ? this.nextAppendSequence : 1
          fd.append('start_sequence', String(baseSeq + this.stagedModels.length))
          const existingList = [
            ...this.existingDbVersions.map(v => v.versionCode),
            ...this.stagedModels.map(m => m.version_code),
          ]
          fd.append('existing_version_codes', JSON.stringify(existingList))
        }
        if (selectedSheetsOverride) {
          fd.append('selected_sheets', JSON.stringify(selectedSheetsOverride))
        }

        const res = await examsService.parseReadyModelsPreview(fd)
        const incoming = (res.models || []).map(m => ({
          ...m,
          version_code: this.formatModelCode(m.version_code, m.sequence_order),
          _uid: `m_${this.uidCounter++}`,
        }))
        this.autoDetectedNotices = res.auto_detected_notices || []
        this.rejectedFiles = res.rejected_files || []

        const effectiveMode = res.effective_import_mode || this.importMode
        if (selectedSheetsOverride && this.lastMultiSheetFile) {
          const targetFileName = this.lastMultiSheetFile.name
          const others = this.stagedModels.filter(m => m.source_file_name !== targetFileName)
          this.stagedModels = [...others, ...incoming]
          this.availableSheets = res.available_sheets || this.availableSheets
          this.sheetsSelectionDirty = false
        } else {
          if (effectiveMode === 'ministry_package') {
            this.importMode = 'ministry_package'
            this.availableSheets = []
          } else if (this.importMode === 'multi_sheet') {
            this.lastMultiSheetFile = files[0]
            this.availableSheets = res.available_sheets || []
            this.sheetsSelectionDirty = false
          } else if (this.importMode === 'single_sheet_column') {
            this.availableSheets = []
          } else if (res.available_sheets && res.available_sheets.length > 1) {
            this.lastMultiSheetFile = files[files.length - 1]
            this.availableSheets = res.available_sheets
            this.sheetsSelectionDirty = false
          }
          // Always append newly uploaded models so previous basket items are NEVER wiped.
          this.stagedModels = [...this.stagedModels, ...incoming]
        }

        if (Array.isArray(res.shared_auxiliary_assets) && res.shared_auxiliary_assets.length) {
          this.stagedAuxiliaryAssets = res.shared_auxiliary_assets
        }
        if ((!this.meta.title || this.autoFilledTitle) && res.detected_title) {
          this.meta.title = res.detected_title
          this.autoFilledTitle = true
        }
        if ((!this.meta.total_marks || this.autoFilledTotalMarks) && res.validation_report?.computed_total_marks) {
          this.meta.total_marks = res.validation_report.computed_total_marks
          this.autoFilledTotalMarks = true
        }

        if (incoming.length === 0 && this.rejectedFiles.length > 0) {
          this.notify('تم رفض الملف لأنه لا يطابق هيكل نماذج الاختبار المعتمد في النظام.', 'error')
        } else if (incoming.length === 0) {
          this.notify('لم يتم استخراج أي نماذج صالحة من الملفات المختارة.', 'warning')
        } else if (incoming.length > 0) {
          this.notify(
            `تم فحص وإضافة (${incoming.length}) نموذجاً إلى سلة الرفع.`,
            res.validation_report?.total_errors ? 'warning' : 'success'
          )
        }
      } catch (err) {
        const msg = err?.response?.data?.message || 'حدث خطأ أثناء قراءة ملفات الإكسل.'
        this.notify(msg, 'error')
      } finally {
        this.parsing = false
      }
    },

    async getStagedTableData(tableParams = null) {
      if (tableParams?.params) {
        const p = tableParams.params
        if (p.search !== undefined) {
          const next = String(p.search || '')
          if (next !== this.stagedSearch) {
            this.stagedSearch = next
            this.stagedPage = 1
          }
        }
        if (p.page) this.stagedPage = Number(p.page)
        const nextSize = p.page_size || p.perPage
        if (nextSize) this.stagedPerPage = Number(nextSize)
      }
      return this.stagedTableItems
    },

    toggleSheetSelection(sh) {
      if (sh.is_valid_schema === false) return
      sh.selected = !sh.selected
      this.sheetsSelectionDirty = true
    },

    async reparseSelectedSheets() {
      if (!this.lastMultiSheetFile) return
      const chosen = this.availableSheets.filter(s => s.selected && s.is_valid_schema !== false).map(s => s.sheet_name)
      if (!chosen.length) {
        this.notify('يرجى تحديد شيت واحد على الأقل.', 'warning')
        return
      }
      await this.processFiles([this.lastMultiSheetFile], chosen)
    },

    recomputeLocalAudit() {
      // Computed `auditSummary` recalculates automatically
    },

    formatModelCode(rawCode, fallbackSeq = 1) {
      const s = String(rawCode || '').trim()
      const m = s.match(/(\d+)/)
      const numStr = m ? m[1].padStart(2, '0') : String(fallbackSeq || 1).padStart(2, '0')
      return `${this.codePrefix}${numStr}`
    },

    applyCodePrefixToAllStaged() {
      if (this.isCodePrefixLocked) {
        const firstCode = String(this.existingDbVersions?.[0]?.versionCode || '')
        if (/^PAT\d+/i.test(firstCode)) this.codePrefix = 'PAT'
        else if (/^M\d+/i.test(firstCode)) this.codePrefix = 'M'
      }
      this.stagedModels.forEach((m, idx) => {
        m.version_code = this.formatModelCode(m.version_code, m.sequence_order || idx + 1)
      })
    },

    openModelPreview(model) {
      const idx = this.stagedModels.findIndex(m => m._uid === model._uid)
      this.previewModelIndex = idx >= 0 ? idx : 0
      this.previewDialog = true
      this.$nextTick(() => {
        if (this.$refs.previewQuestionsContainer) {
          this.$refs.previewQuestionsContainer.scrollTop = 0
        }
      })
    },

    stepPreviewModel(delta) {
      const next = this.previewModelIndex + delta
      if (next < 0 || next >= this.stagedModels.length) return
      this.previewModelIndex = next
      this.$nextTick(() => {
        if (this.$refs.previewQuestionsContainer) {
          this.$refs.previewQuestionsContainer.scrollTop = 0
        }
      })
    },

    // ── Manual & Unmatched Image Linking inside Preview ──
    recalcModelMeta(model) {
      if (!model) return
      const qs = model.questions || []
      model.questions_count = qs.length
      model.total_marks = Number(qs.reduce((s, q) => s + (Number(q.mark) || 0), 0).toFixed(2))
      model.images_count = qs.reduce(
        (s, q) => s + (q.image ? 1 : 0) + (q.options || []).filter(o => o.image).length,
        0
      )
      // Remove unmatched warning if no unmatched images remain
      if (!(model.unmatched_images && model.unmatched_images.length)) {
        model.warnings = (model.warnings || []).filter(w => w.code !== 'WARN_UNMATCHED_IMAGES')
        if (!(model.errors && model.errors.length) && !(model.warnings && model.warnings.length)) {
          model.status = 'valid'
        }
      }
    },

    triggerManualQuestionImage(question) {
      this.manualImageTargetQ = question
      if (this.$refs.manualQuestionImageInput) {
        this.$refs.manualQuestionImageInput.value = ''
        this.$refs.manualQuestionImageInput.click()
      }
    },

    async onManualQuestionImageSelected(e) {
      const file = e.target?.files?.[0]
      e.target.value = ''
      if (!file || !this.manualImageTargetQ) return
      const targetQ = this.manualImageTargetQ
      this.uploadingManualImageForOrder = targetQ.order_index
      try {
        const fd = new FormData()
        fd.append('file', file)
        const res = await examsService.stageReadyModelImage(fd)
        targetQ.image = res.image
        targetQ.source_image_name = res.file_name
        this.recalcModelMeta(this.previewModel)
        this.notify(`تم إرفاق الصورة «${res.file_name}» بالسؤال رقم ${targetQ.order_index}.`, 'success')
      } catch (err) {
        this.notify(err?.response?.data?.message || 'تعذر رفع الصورة.', 'error')
      } finally {
        this.uploadingManualImageForOrder = null
        this.manualImageTargetQ = null
      }
    },

    removeQuestionImage(question) {
      question.image = null
      question.source_image_name = null
      this.recalcModelMeta(this.previewModel)
    },

    linkUnmatchedToQuestion(uIdx) {
      const m = this.previewModel
      if (!m || !m.unmatched_images?.[uIdx]) return
      const item = m.unmatched_images[uIdx]
      const targetQ = (m.questions || []).find(q => q.order_index === item._targetQOrder)
      if (!targetQ) return
      targetQ.image = item.image
      targetQ.source_image_name = item.file_name
      m.unmatched_images.splice(uIdx, 1)
      this.recalcModelMeta(m)
      this.notify(`تم ربط الصورة «${item.file_name}» بالسؤال رقم ${targetQ.order_index}.`, 'success')
    },

    addUnmatchedAsEssay(uIdx) {
      const m = this.previewModel
      if (!m || !m.unmatched_images?.[uIdx]) return
      const item = m.unmatched_images[uIdx]
      const nextOrder = (m.questions?.length || 0) + 1
      m.questions.push({
        excel_row: 0,
        raw_question_number: nextOrder,
        order_index: nextOrder,
        section_header: 'سؤال مقالي:',
        question_type: 'Essay',
        content: 'أجب عن السؤال المقالي الموضح في الصورة التالية:',
        image: item.image,
        options: [],
        correct_option_index: null,
        correct_answer_raw: '',
        answer_text: 'سؤال مقالي يُصحح يدوياً.',
        mark: 4,
        source_image_name: item.file_name,
        errors: [],
        warnings: [],
      })
      m.unmatched_images.splice(uIdx, 1)
      this.recalcModelMeta(m)
      this.notify(`تمت إضافة «${item.file_name}» كسؤال مقالي رقم ${nextOrder}.`, 'success')
    },

    ignoreUnmatchedImage(uIdx) {
      const m = this.previewModel
      if (!m || !m.unmatched_images?.[uIdx]) return
      m.unmatched_images.splice(uIdx, 1)
      this.recalcModelMeta(m)
    },

    openEditModelDialog(model) {
      this.editModelTargetUid = model._uid
      this.editModelForm = {
        version_code: model.version_code || '',
        display_label: model.display_label || '',
      }
      this.editModelDialog = true
    },

    saveEditedModel() {
      const target = this.stagedModels.find(m => m._uid === this.editModelTargetUid)
      if (target) {
        target.version_code = (this.editModelForm.version_code || '').trim() || target.version_code
        target.display_label = (this.editModelForm.display_label || '').trim() || target.display_label
        const msg = `تم تعديل رمز واسم النموذج (${target.version_code}) بنجاح.`
        if (this.$alert) this.$alert('success', { message: msg })
        else this.notify(msg, 'success')
      }
      this.editModelDialog = false
      this.editModelTargetUid = null
    },

    removeStagedModel(idx) {
      this.stagedModels.splice(idx, 1)
    },

    removeStagedModelByUid(uid) {
      if (this.isImportBusy) return
      const idx = this.stagedModels.findIndex(m => m._uid === uid)
      if (idx >= 0) this.stagedModels.splice(idx, 1)
    },

    clearQueue(force = false) {
      if (!force && this.isImportBusy) return
      this.stagedModels = []
      this.stagedAuxiliaryAssets = []
      this.availableSheets = []
      this.sheetsSelectionDirty = false
      this.autoDetectedNotices = []
      this.rejectedFiles = []
      this.lastMultiSheetFile = null
      this.stagedSearch = ''
      this.stagedPage = 1
      if (!this.activeAppendExamId) {
        if (this.autoFilledTitle) {
          this.meta.title = ''
          this.autoFilledTitle = false
        }
        if (this.autoFilledTotalMarks) {
          this.meta.total_marks = null
          this.autoFilledTotalMarks = false
        }
      }
    },

    resetAll() {
      if (this.isImportBusy) return
      this.clearQueue(true)
      this.lastSavedExam = null
      this.existingDraftMatches = []
      this.existingDbVersions = []
      this.autoFilledTitle = false
      this.autoFilledTotalMarks = false
      this.meta = {
        institution_type: this.meta.institution_type || 'school',
        year: null,
        stage: null,
        class_track: null,
        subject: null,
        college: null,
        department: null,
        specialization: null,
        semester_subject: null,
        institute_field: null,
        institute_edu_system: null,
        institute_spec: null,
        institute_curriculum: null,
        institute_subject: null,
        title: '',
        total_marks: null,
      }
      if (this.$refs.excelInput) this.$refs.excelInput.value = ''
      if (this.$refs.folderInput) this.$refs.folderInput.value = ''
      this.notify('تم تصفير الشاشة بالكامل وجاهزة لرفع اختبار جديد.', 'info')
    },

    stopImportJobPolling() {
      if (this._importJobPollTimer) {
        clearInterval(this._importJobPollTimer)
        this._importJobPollTimer = null
      }
    },

    startImportJobPolling(jobId) {
      this.stopImportJobPolling()
      this._importJobPollTimer = setInterval(() => this.pollImportJobStatus(jobId), 1000)
    },

    async resumeActiveImportJob() {
      try {
        const res = await readyModelsImportJobService.getActiveJob(this.activeAppendExamId || null)
        if (res?.job?.is_active) {
          this.activeImportJob = res.job
          this.startImportJobPolling(res.job.id)
        }
      } catch (err) {
        console.warn('Could not check active ready-models import job:', err)
      }
    },

    async pollImportJobStatus(jobId) {
      if (!jobId || this._importPollInFlight) return
      this._importPollInFlight = true
      try {
        const res = await readyModelsImportJobService.getJobStatus(jobId)
        const job = res?.job
        if (!job) return
        this.activeImportJob = job
        if (!job.is_active) {
          this.stopImportJobPolling()
          if (job.status === 'completed') {
            this.handleImportJobCompleted(job)
          } else if (job.status === 'failed') {
            this.notify(job.error_message || 'تعذر حفظ النماذج في الخلفية.', 'error')
          }
        }
      } catch (err) {
        console.warn('Failed polling ready-models import job:', err)
      } finally {
        this._importPollInFlight = false
      }
    },

    handleImportJobCompleted(job) {
      const r = job?.result || {}
      const examId = r.exam_id || job.target_exam_id
      const savedTitle = r.exam_title || job.exam_title || this.meta.title || 'الاختبار'
      const savedCount = r.models_count || job.processed_models || 0
      this.notify(r.message || job.stage_label || 'تم حفظ النماذج الجاهزة بنجاح.', 'success')
      if (examId) {
        this.lastSavedExam = { id: examId, title: savedTitle, count: savedCount }
      }
      this.clearQueue(true)
      if (job.operation_mode === 'commit' && !this.activeAppendExamId) {
        this.meta.subject = null
        this.meta.semester_subject = null
        this.meta.institute_subject = null
        this.meta.title = ''
        this.meta.total_marks = null
        this.autoFilledTitle = false
        this.autoFilledTotalMarks = false
      }
    },

    async commitModels(skipDuplicateCheck = false) {
      if (!this.canCommit) return
      if (!skipDuplicateCheck && !this.activeAppendExamId && this.existingDraftMatches.length > 0) {
        this.duplicateConfirmDialog = true
        return
      }
      this.committing = true
      try {
        const cleanModels = this.stagedModels.map((m, idx) => ({
          sequence_order: idx + 1,
          version_code: m.version_code,
          display_label: m.display_label,
          source_file_name: m.source_file_name,
          source_sheet_name: m.source_sheet_name,
          questions: m.questions,
        }))

        const res = this.activeAppendExamId
          ? await readyModelsImportJobService.startAppendJob(this.activeAppendExamId, {
              import_mode: this.importMode,
              shared_auxiliary_assets: this.stagedAuxiliaryAssets,
              models: cleanModels,
            })
          : await readyModelsImportJobService.startCommitJob({
              institution_type: this.meta.institution_type,
              year: this.meta.year,
              class_track: this.meta.class_track,
              subject: this.meta.subject,
              semester_subject: this.meta.semester_subject,
              institute_subject: this.meta.institute_subject,
              title: this.meta.title,
              total_marks: this.meta.total_marks || this.computedMarksFromFiles,
              import_mode: this.importMode,
              shared_auxiliary_assets: this.stagedAuxiliaryAssets,
              models: cleanModels,
            })

        if (res?.job) {
          this.activeImportJob = res.job
          this.notify(res.message || 'بدأت عملية حفظ النماذج في الخلفية.', 'info')
          if (res.job.is_active) {
            this.startImportJobPolling(res.job.id)
          } else if (res.job.status === 'completed') {
            this.handleImportJobCompleted(res.job)
          }
        }
      } catch (err) {
        const msg = err?.response?.data?.message || 'تعذر بدء حفظ النماذج، يرجى مراجعة الأخطاء.'
        this.notify(msg, 'error')
      } finally {
        this.committing = false
      }
    },

    confirmCreateDuplicateExam() {
      this.duplicateConfirmDialog = false
      this.commitModels(true)
    },
  },
}
</script>

<style scoped>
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
.ready-dropzone {
  border: 2px dashed rgba(var(--v-theme-primary), 0.35);
  background: rgba(var(--v-theme-primary), 0.03);
  transition: all 0.2s ease;
}
.ready-dropzone:hover,
.ready-dropzone.is-dragover {
  border-color: rgb(var(--v-theme-primary));
  background: rgba(var(--v-theme-primary), 0.08);
}
.ready-primary-btn { background: #2563eb !important; color: #ffffff !important; }

.delivery-mode-toggle {
  display: flex !important;
  flex-wrap: wrap !important;
  height: auto !important;
  min-height: 38px;
}
.delivery-mode-toggle :deep(.v-btn) {
  flex: 1 1 170px;
  min-height: 36px;
  height: auto !important;
  padding-block: 6px !important;
  white-space: normal;
}

.rm-staged-table :deep(th),
.rm-staged-table :deep(td) {
  padding-inline: 10px !important;
}

/* ─── تنسيق مربعات رقم السؤال والنوع والدرجة والخيارات في معاينة النموذج ─── */
.q-section-banner {
  background: rgba(var(--v-theme-primary), 0.06);
  border: 1px solid rgba(var(--v-theme-primary), 0.22);
  border-right: 4px solid rgb(var(--v-theme-primary));
  color: rgb(var(--v-theme-primary));
  line-height: 1.6;
}

.q-preview-card {
  transition: border-color 0.15s ease, box-shadow 0.15s ease;
}
.q-preview-card:hover {
  border-color: rgba(var(--v-theme-primary), 0.35) !important;
  box-shadow: 0 3px 10px rgba(0, 0, 0, 0.04);
}

.q-num-box {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  gap: 4px;
  min-width: 52px;
  height: 30px;
  padding: 0 9px;
  border-radius: 7px;
  background: rgb(var(--v-theme-primary));
  color: #ffffff;
  font-size: 12px;
  font-weight: 800;
  line-height: 1;
  box-shadow: 0 1px 3px rgba(var(--v-theme-primary), 0.28);
}
.q-num-prefix {
  opacity: 0.85;
  font-size: 11px;
}
.q-num-val {
  font-size: 13px;
  font-weight: 900;
}

.q-meta-box {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  gap: 5px;
  height: 28px;
  padding: 0 10px;
  border-radius: 7px;
  font-size: 11.5px;
  font-weight: 800;
  line-height: 1;
  white-space: nowrap;
  border: 1px solid transparent;
}
.q-meta-mcq {
  background: rgba(37, 99, 235, 0.08);
  border-color: rgba(37, 99, 235, 0.28);
  color: #1d4ed8;
}
.q-meta-tf {
  background: rgba(13, 148, 136, 0.09);
  border-color: rgba(13, 148, 136, 0.3);
  color: #0f766e;
}
.q-meta-essay {
  background: rgba(217, 119, 6, 0.09);
  border-color: rgba(217, 119, 6, 0.3);
  color: #b45309;
}
.q-meta-mark {
  background: rgba(22, 163, 74, 0.09);
  border-color: rgba(22, 163, 74, 0.3);
  color: #15803d;
}

.q-opt-letter {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  width: 26px;
  height: 26px;
  border-radius: 6px;
  font-size: 12px;
  font-weight: 800;
  background: rgba(100, 116, 139, 0.12);
  border: 1px solid rgba(100, 116, 139, 0.28);
  color: #334155;
}
.q-opt-letter-correct {
  background: #16a34a;
  border-color: #15803d;
  color: #ffffff;
}

.guide-list {
  line-height: 2.15;
}
.guide-list li + li {
  margin-top: 6px;
}
.guide-code {
  display: inline-block;
  direction: ltr;
  unicode-bidi: isolate;
  font-family: ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, monospace;
  font-size: 11.5px;
  font-weight: 700;
  line-height: 1.4;
  padding: 1px 7px;
  margin: 0 2px;
  border-radius: 6px;
  background: rgba(37, 99, 235, 0.08);
  border: 1px solid rgba(37, 99, 235, 0.22);
  color: #1e40af;
  vertical-align: baseline;
}
.guide-tag {
  display: inline-block;
  unicode-bidi: isolate;
  font-size: 11.5px;
  font-weight: 700;
  line-height: 1.4;
  padding: 1px 7px;
  margin: 0 2px;
  border-radius: 6px;
  background: rgba(15, 23, 42, 0.06);
  border: 1px solid rgba(15, 23, 42, 0.14);
  color: #1e293b;
}
</style>
